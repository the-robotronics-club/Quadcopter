/// \file Px4LockstepBridge.cc
/// Ignition Gazebo (Fortress) system that flies a multirotor with PX4 SITL.
///
/// PX4's own gz_bridge only supports gz-sim 8+.  This system speaks PX4's
/// simulator MAVLink API instead (TCP 4560, HIL_SENSOR / HIL_ACTUATOR_CONTROLS),
/// so a stock PX4 SITL binary can be used with Ignition Gazebo 6.
///
/// Each physics step: apply rotor wrench -> physics -> send IMU/baro sample ->
/// block until PX4 answers with actuator controls (lockstep).
///
/// No HIL_GPS message exists in this file: the vehicle is GPS-denied by
/// construction.
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <mutex>
#include <random>
#include <string>
#include <vector>

#include <ignition/gazebo/Link.hh>
#include <ignition/gazebo/Model.hh>
#include <ignition/gazebo/System.hh>
#include <ignition/gazebo/Util.hh>
#include <ignition/gazebo/components/AngularVelocity.hh>
#include <ignition/gazebo/components/JointVelocityCmd.hh>
#include <ignition/gazebo/components/LinearAcceleration.hh>
#include <ignition/gazebo/components/LinearVelocity.hh>
#include <ignition/gazebo/components/Pose.hh>
#include <ignition/msgs/laserscan.pb.h>
#include <ignition/plugin/Register.hh>
#include <ignition/transport/Node.hh>

#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Waddress-of-packed-member"
#pragma GCC diagnostic ignored "-Wpedantic"
#include <mavlink/v2.0/common/mavlink.h>
#pragma GCC diagnostic pop

using namespace ignition;
using namespace ignition::gazebo;

namespace airmouse
{
struct Rotor
{
  Entity joint{kNullEntity};
  math::Vector3d pos;   // body FLU [m]
  int dir{1};           // +1 = CCW seen from above
  double speed{0};      // [rad/s]
};

class Px4LockstepBridge : public System,
                          public ISystemConfigure,
                          public ISystemPreUpdate,
                          public ISystemPostUpdate
{
  public: ~Px4LockstepBridge() override
  {
    if (this->client >= 0) ::close(this->client);
    if (this->listener >= 0) ::close(this->listener);
  }

  public: void Configure(const Entity &_entity,
      const std::shared_ptr<const sdf::Element> &_sdf,
      EntityComponentManager &_ecm, EventManager &) override
  {
    Model model(_entity);
    auto get = [&](const char *_k, double _d)
    { return _sdf->Get<double>(_k, _d).first; };

    this->port = _sdf->Get<int>("port", 4560).first;
    // The launcher can move the port so several simulations can coexist.
    if (const char *p = std::getenv("AIRMOUSE_HIL_PORT"))
      this->port = std::atoi(p);
    this->maxSpeed = get("max_rotor_speed", this->maxSpeed);
    this->maxThrust = get("max_rotor_thrust", this->maxThrust);
    this->momentConstant = get("moment_constant", this->momentConstant);
    this->timeUp = get("time_constant_up", this->timeUp);
    this->timeDown = get("time_constant_down", this->timeDown);
    this->linearDrag = get("linear_drag", this->linearDrag);
    this->accNoise = get("accel_noise", this->accNoise);
    this->gyroNoise = get("gyro_noise", this->gyroNoise);
    this->baroNoise = get("baro_noise", this->baroNoise);

    this->linkEntity = model.LinkByName(_ecm,
        _sdf->Get<std::string>("link", "base_link").first);
    if (this->linkEntity == kNullEntity)
    {
      ignerr << "Px4LockstepBridge: link not found\n";
      return;
    }
    this->link = Link(this->linkEntity);
    this->link.EnableVelocityChecks(_ecm, true);
    this->link.EnableAccelerationChecks(_ecm, true);

    auto sdfCopy = _sdf->Clone();
    for (auto e = sdfCopy->GetElement("rotor"); e;
         e = e->GetNextElement("rotor"))
    {
      Rotor r;
      r.pos = e->Get<math::Vector3d>("position");
      r.dir = e->Get<std::string>("direction") == "ccw" ? 1 : -1;
      r.joint = model.JointByName(_ecm, e->Get<std::string>("joint"));
      this->rotors.push_back(r);
    }

    this->node.Subscribe(_sdf->Get<std::string>("range_topic",
          "/airmouse/range_down").first, &Px4LockstepBridge::OnRange, this);

    this->listener = ::socket(AF_INET, SOCK_STREAM, 0);
    int one = 1;
    ::setsockopt(this->listener, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    a.sin_port = htons(static_cast<uint16_t>(this->port));
    if (::bind(this->listener, reinterpret_cast<sockaddr *>(&a), sizeof a) ||
        ::listen(this->listener, 1))
    {
      ignerr << "Px4LockstepBridge: cannot listen on port " << this->port
             << "\n";
      ::close(this->listener);
      this->listener = -1;
      return;
    }
    ::fcntl(this->listener, F_SETFL, O_NONBLOCK);
    ignmsg << "Px4LockstepBridge: waiting for PX4 on TCP " << this->port
           << "\n";
  }

  public: void PreUpdate(const UpdateInfo &_info,
      EntityComponentManager &_ecm) override
  {
    if (_info.paused || this->linkEntity == kNullEntity) return;
    const double dt = std::chrono::duration<double>(_info.dt).count();
    const auto pose = this->link.WorldPose(_ecm);
    if (!pose || dt <= 0) return;

    math::Vector3d force, torque;
    for (size_t i = 0; i < this->rotors.size(); ++i)
    {
      auto &r = this->rotors[i];
      const double cmd = this->armed ?
        std::clamp<double>(this->controls[i], 0.0, 1.0) * this->maxSpeed : 0.0;
      const double tau = cmd > r.speed ? this->timeUp : this->timeDown;
      r.speed += (cmd - r.speed) * (1.0 - std::exp(-dt / tau));
      const double n = r.speed / this->maxSpeed;
      const double thrust = this->maxThrust * n * n;
      const math::Vector3d f(0, 0, thrust);
      force += f;
      torque += r.pos.Cross(f);
      torque.Z() -= r.dir * this->momentConstant * thrust;

      if (r.joint != kNullEntity)  // visual only, slowed down for rendering
      {
        const std::vector<double> v{r.dir * r.speed * 0.02};
        auto c = _ecm.Component<components::JointVelocityCmd>(r.joint);
        if (c) c->Data() = v;
        else _ecm.CreateComponent(r.joint, components::JointVelocityCmd(v));
      }
    }
    math::Vector3d forceW = pose->Rot().RotateVector(force);
    if (auto v = this->link.WorldLinearVelocity(_ecm))
      forceW -= *v * this->linearDrag;
    this->link.AddWorldWrench(_ecm, forceW, pose->Rot().RotateVector(torque));
  }

  public: void PostUpdate(const UpdateInfo &_info,
      const EntityComponentManager &_ecm) override
  {
    if (_info.paused || this->linkEntity == kNullEntity) return;
    this->Accept();
    if (this->client < 0) return;

    const auto pose = this->link.WorldPose(_ecm);
    const auto acc = this->link.WorldLinearAcceleration(_ecm);
    const auto omega = this->link.WorldAngularVelocity(_ecm);
    if (!pose || !acc || !omega) return;

    const uint64_t t = static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::microseconds>(
          _info.simTime).count());
    const auto inv = pose->Rot().Inverse();
    auto g = [&](double s) { return s * this->gauss(this->rng); };

    // Slowly wandering biases, MEMS grade.
    for (int i = 0; i < 3; ++i)
    {
      this->accBias[i] = std::clamp(this->accBias[i] + g(2e-5), -0.05, 0.05);
      this->gyroBias[i] = std::clamp(this->gyroBias[i] + g(1e-6), -3e-3, 3e-3);
    }
    const auto a = inv.RotateVector(*acc + math::Vector3d(0, 0, 9.8));
    const auto w = inv.RotateVector(*omega);

    mavlink_hil_sensor_t s{};
    s.time_usec = t;
    s.xacc = a.X() + this->accBias[0] + g(this->accNoise);     // FLU -> FRD
    s.yacc = -(a.Y() + this->accBias[1] + g(this->accNoise));
    s.zacc = -(a.Z() + this->accBias[2] + g(this->accNoise));
    s.xgyro = w.X() + this->gyroBias[0] + g(this->gyroNoise);
    s.ygyro = -(w.Y() + this->gyroBias[1] + g(this->gyroNoise));
    s.zgyro = -(w.Z() + this->gyroBias[2] + g(this->gyroNoise));
    s.temperature = 25;
    s.fields_updated = 0x3F;

    if (t - this->lastMag >= 20000)
    {
      // Earth field, ENU [Gauss].  Present for realism; the airframe file
      // disables its use because indoor fields are unreliable.
      const auto m = inv.RotateVector(math::Vector3d(0.0045, 0.34, -0.33));
      s.xmag = m.X() + g(0.002);
      s.ymag = -m.Y() + g(0.002);
      s.zmag = -m.Z() + g(0.002);
      s.fields_updated |= 0x1C0;
      this->lastMag = t;
    }
    if (t - this->lastBaro >= 20000)
    {
      const double alt = 760.0 + pose->Pos().Z() + g(this->baroNoise);
      s.pressure_alt = alt;
      s.abs_pressure = 1013.25 * std::pow(1.0 - 2.25577e-5 * alt, 5.25588);
      s.fields_updated |= 0x1A00;
      this->lastBaro = t;
    }
    mavlink_message_t msg;
    mavlink_msg_hil_sensor_encode(1, 200, &msg, &s);
    this->Send(msg);

    {
      std::lock_guard<std::mutex> l(this->rangeMutex);
      if (this->rangeFresh)
      {
        this->rangeFresh = false;
        mavlink_distance_sensor_t d{};
        d.time_boot_ms = t / 1000;
        d.min_distance = 5;
        d.max_distance = 800;
        d.current_distance = static_cast<uint16_t>(
            std::lround(std::clamp(this->range, 0.0, 8.0) * 100));
        d.type = MAV_DISTANCE_SENSOR_LASER;
        d.orientation = MAV_SENSOR_ROTATION_PITCH_270;
        d.signal_quality = 100;
        mavlink_msg_distance_sensor_encode(1, 200, &msg, &d);
        this->Send(msg);
      }
    }
    this->Receive();
  }

  private: void OnRange(const msgs::LaserScan &_m)
  {
    if (_m.ranges_size() == 0) return;
    const double r = _m.ranges(_m.ranges_size() / 2);
    if (!std::isfinite(r)) return;
    std::lock_guard<std::mutex> l(this->rangeMutex);
    this->range = r;
    this->rangeFresh = true;
  }

  private: void Accept()
  {
    if (this->client >= 0 || this->listener < 0) return;
    const int fd = ::accept(this->listener, nullptr, nullptr);
    if (fd < 0) return;
    int one = 1;
    ::setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
    this->client = fd;
    this->gotActuators = false;
    ignmsg << "Px4LockstepBridge: PX4 connected\n";
  }

  private: void Drop(const char *_why)
  {
    ignwarn << "Px4LockstepBridge: PX4 disconnected (" << _why << ")\n";
    ::close(this->client);
    this->client = -1;
    this->armed = false;
    this->controls.fill(0);
  }

  private: void Send(const mavlink_message_t &_msg)
  {
    if (this->client < 0) return;
    uint8_t buf[MAVLINK_MAX_PACKET_LEN];
    const int n = mavlink_msg_to_send_buffer(buf, &_msg);
    if (::send(this->client, buf, n, MSG_NOSIGNAL) != n) this->Drop("send");
  }

  /// Wait for the actuator reply.  Until PX4 has booted far enough to produce
  /// one we only poll briefly, otherwise simulated time could never advance.
  private: void Receive()
  {
    if (this->client < 0) return;
    const auto deadline = std::chrono::steady_clock::now() +
      (this->gotActuators ? std::chrono::milliseconds(500)
                          : std::chrono::milliseconds(2));
    bool done = false;
    while (!done && this->client >= 0)
    {
      const auto left = std::chrono::duration_cast<std::chrono::milliseconds>(
          deadline - std::chrono::steady_clock::now()).count();
      pollfd p{this->client, POLLIN, 0};
      if (::poll(&p, 1, std::max<int>(0, left)) <= 0)
      {
        if (this->gotActuators && ++this->missed % 250 == 1)
          ignwarn << "Px4LockstepBridge: lockstep reply missed ("
                  << this->missed << ")\n";
        return;
      }
      uint8_t buf[4096];
      const ssize_t n = ::recv(this->client, buf, sizeof buf, 0);
      if (n <= 0) { this->Drop("recv"); return; }
      for (ssize_t i = 0; i < n; ++i)
      {
        mavlink_message_t m;
        if (!mavlink_parse_char(MAVLINK_COMM_0, buf[i], &m, &this->status))
          continue;
        if (m.msgid != MAVLINK_MSG_ID_HIL_ACTUATOR_CONTROLS) continue;
        mavlink_hil_actuator_controls_t c;
        mavlink_msg_hil_actuator_controls_decode(&m, &c);
        for (size_t k = 0; k < this->controls.size(); ++k)
          this->controls[k] = c.controls[k];
        this->armed = c.mode & MAV_MODE_FLAG_SAFETY_ARMED;
        this->gotActuators = true;
        done = true;
      }
    }
  }

  private: Link link;
  private: Entity linkEntity{kNullEntity};
  private: std::vector<Rotor> rotors;
  private: transport::Node node;
  private: int port{4560}, listener{-1}, client{-1};
  private: mavlink_status_t status{};
  private: std::array<float, 16> controls{};
  private: bool armed{false}, gotActuators{false};
  private: uint64_t missed{0}, lastMag{0}, lastBaro{0};
  private: std::mutex rangeMutex;
  private: double range{0};
  private: bool rangeFresh{false};
  private: std::array<double, 3> accBias{}, gyroBias{};
  private: std::mt19937 rng{7};
  private: std::normal_distribution<double> gauss{0.0, 1.0};
  private: double maxSpeed{2200}, maxThrust{8.5}, momentConstant{0.016};
  private: double timeUp{0.02}, timeDown{0.03}, linearDrag{0.25};
  private: double accNoise{0.05}, gyroNoise{0.003}, baroNoise{0.1};
};
}  // namespace airmouse

IGNITION_ADD_PLUGIN(airmouse::Px4LockstepBridge, ignition::gazebo::System,
    ignition::gazebo::ISystemConfigure, ignition::gazebo::ISystemPreUpdate,
    ignition::gazebo::ISystemPostUpdate)
