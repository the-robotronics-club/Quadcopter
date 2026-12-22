// Connects PX4 SITL to Gazebo Ignition Fortress.
//
// PX4's built-in gz_bridge needs Gazebo Harmonic or newer. PX4 also accepts a
// simulator over MAVLink (TCP 4560): it consumes HIL_SENSOR / HIL_GPS and
// answers with HIL_ACTUATOR_CONTROLS. This process translates between that
// protocol and Ignition Transport, so an unmodified PX4 can fly in Fortress.
//
// PX4's clock follows the IMU timestamps sent here, so PX4 time == sim time.

#include <arpa/inet.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <csignal>
#include <iostream>
#include <mutex>
#include <string>

#include <ignition/math/Quaternion.hh>
#include <ignition/msgs.hh>
#include <ignition/transport/Node.hh>

#include <mavlink/v2.0/common/mavlink.h>

namespace
{
std::atomic<bool> g_run{true};

constexpr uint32_t kImuFields = 0x3F;      // accel xyz + gyro xyz
constexpr uint32_t kMagFields = 0x1C0;     // mag xyz
constexpr uint32_t kBaroFields = 0x1A00;   // abs pressure, pressure altitude, temperature

class Bridge
{
public:
  Bridge(const std::string & world, const std::string & model, int port,
    double min_speed, double max_speed, bool gps)
  : model_(model), port_(port), min_speed_(min_speed), max_speed_(max_speed), gps_(gps)
  {
    const std::string base =
      "/world/" + world + "/model/" + model + "/link/base_link/sensor/";
    subscribe(base + "imu_sensor/imu", &Bridge::onImu);
    subscribe(base + "air_pressure_sensor/air_pressure", &Bridge::onBaro);
    subscribe("/range_down", &Bridge::onRange);
    if (gps) {
      subscribe(base + "navsat_sensor/navsat", &Bridge::onGps);
    }
    motor_pub_ = node_.Advertise<ignition::msgs::Actuators>(
      "/" + model + "/command/motor_speed");
  }

  int run()
  {
    const int server = ::socket(AF_INET, SOCK_STREAM, 0);
    const int yes = 1;
    ::setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(port_);
    if (::bind(server, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) != 0 ||
      ::listen(server, 1) != 0)
    {
      std::cerr << "Cannot listen on TCP " << port_ << std::endl;
      return 1;
    }
    std::cout << "Waiting for PX4 on TCP " << port_ << std::endl;

    while (g_run) {
      pollfd pfd{server, POLLIN, 0};
      if (::poll(&pfd, 1, 200) <= 0) {continue;}
      const int client = ::accept(server, nullptr, nullptr);
      if (client < 0) {continue;}
      ::setsockopt(client, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof(yes));
      std::cout << "PX4 connected" << std::endl;
      client_ = client;
      serve(client);
      {
        std::lock_guard<std::mutex> lock(send_mutex_);
        client_ = -1;
        ::close(client);
      }
      publishMotors(nullptr, false);
      std::cout << "PX4 disconnected" << std::endl;
    }
    ::close(server);
    return 0;
  }

private:
  template<typename Msg>
  void subscribe(const std::string & topic, void (Bridge::* callback)(const Msg &))
  {
    if (!node_.Subscribe(topic, callback, this)) {
      std::cerr << "Failed to subscribe to " << topic << std::endl;
    }
  }

  void serve(int client)
  {
    uint8_t buffer[2048];
    mavlink_message_t msg;
    mavlink_status_t status{};
    while (g_run) {
      pollfd pfd{client, POLLIN, 0};
      const int ready = ::poll(&pfd, 1, 200);
      if (ready == 0) {continue;}
      const ssize_t n = ready < 0 ? -1 : ::recv(client, buffer, sizeof(buffer), 0);
      if (n <= 0) {return;}
      for (ssize_t i = 0; i < n; ++i) {
        if (mavlink_parse_char(MAVLINK_COMM_0, buffer[i], &msg, &status) &&
          msg.msgid == MAVLINK_MSG_ID_HIL_ACTUATOR_CONTROLS)
        {
          mavlink_hil_actuator_controls_t controls;
          mavlink_msg_hil_actuator_controls_decode(&msg, &controls);
          publishMotors(controls.controls, controls.mode & MAV_MODE_FLAG_SAFETY_ARMED);
        }
      }
    }
  }

  void publishMotors(const float * controls, bool armed)
  {
    ignition::msgs::Actuators out;
    for (int i = 0; i < 4; ++i) {
      double speed = 0.0;
      if (armed && controls != nullptr && std::isfinite(controls[i])) {
        const double c = std::clamp(static_cast<double>(controls[i]), 0.0, 1.0);
        speed = min_speed_ + c * (max_speed_ - min_speed_);
      }
      out.add_velocity(speed);
    }
    motor_pub_.Publish(out);
  }

  void send(const mavlink_message_t & msg)
  {
    uint8_t buffer[MAVLINK_MAX_PACKET_LEN];
    const uint16_t len = mavlink_msg_to_send_buffer(buffer, &msg);
    std::lock_guard<std::mutex> lock(send_mutex_);
    if (client_ >= 0) {
      ::send(client_, buffer, len, MSG_NOSIGNAL);
    }
  }

  // Fortress's magnetometer reports the wrong field direction (~32 deg dip at
  // Zurich instead of ~63), which PX4 rejects as interference. Rotate the true
  // field for PX4's default SITL location into the body frame instead. The IMU
  // orientation is relative to the spawn pose, so this assumes spawn yaw = 0.
  void setMag(const ignition::msgs::Quaternion & q)
  {
    const ignition::math::Quaterniond body(q.w(), q.x(), q.y(), q.z());
    const auto flu = body.RotateVectorReverse({0.0, 0.215, -0.429});   // ENU, Gauss
    sensor_.xmag = flu.X();
    sensor_.ymag = -flu.Y();
    sensor_.zmag = -flu.Z();
  }

  void onBaro(const ignition::msgs::FluidPressure & msg)
  {
    std::lock_guard<std::mutex> lock(data_mutex_);
    sensor_.abs_pressure = msg.pressure() * 0.01;   // Pa -> hPa
    sensor_.pressure_alt = 44330.0 * (1.0 - std::pow(msg.pressure() / 101325.0, 0.190295));
    sensor_.temperature = 20.0;
    pending_ |= kBaroFields;
  }

  void onImu(const ignition::msgs::IMU & msg)
  {
    mavlink_hil_sensor_t sensor;
    {
      std::lock_guard<std::mutex> lock(data_mutex_);
      const auto & stamp = msg.header().stamp();
      sensor_.time_usec = stamp.sec() * 1000000ULL + stamp.nsec() / 1000;
      sensor_.xacc = msg.linear_acceleration().x();
      sensor_.yacc = -msg.linear_acceleration().y();
      sensor_.zacc = -msg.linear_acceleration().z();
      sensor_.xgyro = msg.angular_velocity().x();
      sensor_.ygyro = -msg.angular_velocity().y();
      sensor_.zgyro = -msg.angular_velocity().z();
      sensor_.fields_updated = kImuFields | pending_;
      // Without GPS there is no compass either, so nothing can lean on it.
      if (gps_ && ++imu_count_ % 5 == 0) {      // 50 Hz
        setMag(msg.orientation());
        sensor_.fields_updated |= kMagFields;
      }
      pending_ = 0;
      sensor = sensor_;
    }
    mavlink_message_t out;
    mavlink_msg_hil_sensor_encode_chan(1, 200, MAVLINK_COMM_1, &out, &sensor);
    send(out);
  }

  void onRange(const ignition::msgs::LaserScan & msg)
  {
    if (msg.ranges_size() == 0) {return;}
    const double range = msg.ranges(0);
    mavlink_distance_sensor_t distance{};
    const auto & stamp = msg.header().stamp();
    distance.time_boot_ms = stamp.sec() * 1000 + stamp.nsec() / 1000000;
    distance.min_distance = std::lround(msg.range_min() * 100);
    distance.max_distance = std::lround(msg.range_max() * 100);
    const bool valid = std::isfinite(range) && range <= msg.range_max();
    distance.current_distance = valid ? std::lround(range * 100) : 0;
    distance.signal_quality = valid ? 100 : 1;     // PX4 maps 1 to "invalid"
    distance.type = MAV_DISTANCE_SENSOR_LASER;
    distance.orientation = MAV_SENSOR_ROTATION_PITCH_270;   // downward
    distance.covariance = 1;
    mavlink_message_t out;
    mavlink_msg_distance_sensor_encode_chan(1, 200, MAVLINK_COMM_3, &out, &distance);
    send(out);
  }

  void onGps(const ignition::msgs::NavSat & msg)
  {
    mavlink_hil_gps_t gps{};
    const auto & stamp = msg.header().stamp();
    gps.time_usec = stamp.sec() * 1000000ULL + stamp.nsec() / 1000;
    if (gps.time_usec < last_gps_us_ + 100000) {return;}
    last_gps_us_ = gps.time_usec;
    gps.fix_type = 3;
    gps.lat = std::lround(msg.latitude_deg() * 1e7);
    gps.lon = std::lround(msg.longitude_deg() * 1e7);
    gps.alt = std::lround(msg.altitude() * 1e3);
    gps.eph = 90;
    gps.epv = 180;
    gps.vn = std::lround(msg.velocity_north() * 100);
    gps.ve = std::lround(msg.velocity_east() * 100);
    gps.vd = std::lround(-msg.velocity_up() * 100);
    gps.vel = std::lround(std::hypot(msg.velocity_north(), msg.velocity_east()) * 100);
    gps.cog = UINT16_MAX;
    gps.satellites_visible = 12;
    mavlink_message_t out;
    mavlink_msg_hil_gps_encode_chan(1, 200, MAVLINK_COMM_2, &out, &gps);
    send(out);
  }

  std::string model_;
  int port_;
  double min_speed_;
  double max_speed_;
  bool gps_;
  ignition::transport::Node::Publisher motor_pub_;
  std::mutex data_mutex_;
  std::mutex send_mutex_;
  mavlink_hil_sensor_t sensor_{};
  uint32_t pending_{0};
  uint32_t imu_count_{0};
  uint64_t last_gps_us_{0};
  int client_{-1};
  // Declared last so it is destroyed first: no callbacks into dead members.
  ignition::transport::Node node_;
};
}  // namespace

int main(int argc, char ** argv)
{
  std::string world = "default";
  std::string model = "x500_nav2";
  int port = 4560;
  double min_speed = 150.0;    // rad/s; match SIM_GZ_EC_MIN/MAX in PX4's x500 airframe
  double max_speed = 1000.0;
  bool gps = false;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--ros-args") {break;}
    if (arg == "--gps") {gps = true; continue;}
    if (i + 1 >= argc) {std::cerr << "Missing value for " << arg << std::endl; return 2;}
    const std::string value = argv[++i];
    if (arg == "--world") {world = value;} else if (arg == "--model") {model = value;} else if (
      arg == "--port") {port = std::stoi(value);} else if (
      arg == "--min-speed") {min_speed = std::stod(value);} else if (
      arg == "--max-speed") {max_speed = std::stod(value);} else {
      std::cerr << "Unknown option " << arg << std::endl;
      return 2;
    }
  }
  std::signal(SIGINT, [](int) {g_run = false;});
  std::signal(SIGTERM, [](int) {g_run = false;});
  return Bridge(world, model, port, min_speed, max_speed, gps).run();
}
