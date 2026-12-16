/// \file SceneDirector.cc
/// World system with two jobs, neither of which the autonomy can see:
///  * <follow>: glide a spectator camera model above a target model (video).
///  * <script>: teleport models through a CSV of poses (detector training
///    images).  Row format: step,model,x,y,z,roll,pitch,yaw
#include <cmath>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include <ignition/common/Console.hh>
#include <ignition/gazebo/Model.hh>
#include <ignition/gazebo/System.hh>
#include <ignition/gazebo/Util.hh>
#include <ignition/gazebo/components/Model.hh>
#include <ignition/gazebo/components/Name.hh>
#include <ignition/gazebo/components/Pose.hh>
#include <ignition/plugin/Register.hh>

using namespace ignition;
using namespace ignition::gazebo;

namespace airmouse
{
class SceneDirector : public System, public ISystemConfigure,
                      public ISystemPreUpdate
{
  public: void Configure(const Entity &,
      const std::shared_ptr<const sdf::Element> &_sdf,
      EntityComponentManager &, EventManager &) override
  {
    this->camera = _sdf->Get<std::string>("camera", "").first;
    this->target = _sdf->Get<std::string>("target", "").first;
    this->offset = _sdf->Get<math::Vector3d>("offset", {-1.0, 0, 3.6}).first;
    const auto path = _sdf->Get<std::string>("script", "").first;
    if (path.empty()) return;
    std::ifstream f(path);
    std::string line;
    while (std::getline(f, line))
    {
      std::stringstream ss(line);
      std::string step, name, v;
      std::getline(ss, step, ',');
      std::getline(ss, name, ',');
      std::vector<double> n;
      while (std::getline(ss, v, ',')) n.push_back(std::stod(v));
      if (n.size() != 6) continue;
      this->script[std::stoull(step)].push_back(
          {name, math::Pose3d(n[0], n[1], n[2], n[3], n[4], n[5])});
    }
    ignmsg << "SceneDirector: " << this->script.size() << " scripted steps\n";
  }

  public: void PreUpdate(const UpdateInfo &_info,
      EntityComponentManager &_ecm) override
  {
    if (_info.paused) return;
    auto it = this->script.find(_info.iterations);
    if (it != this->script.end())
      for (const auto &[name, pose] : it->second)
        Model(this->Find(name, _ecm)).SetWorldPoseCmd(_ecm, pose);

    if (this->camera.empty()) return;
    const Entity cam = this->Find(this->camera, _ecm);
    const Entity tgt = this->Find(this->target, _ecm);
    if (cam == kNullEntity || tgt == kNullEntity) return;
    const auto p = worldPose(tgt, _ecm);
    const double dt = std::chrono::duration<double>(_info.dt).count();
    if (!this->init)
    {
      this->pos = p.Pos();
      this->yaw = p.Rot().Yaw();
      this->init = true;
    }
    // Heading is followed slowly and tilt not at all: a steady picture.
    const double dy = math::Angle(p.Rot().Yaw() - this->yaw).Normalized()
      .Radian();
    this->yaw += dy * (1 - std::exp(-dt / 1.6));
    this->pos += (p.Pos() - this->pos) * (1 - std::exp(-dt / 0.25));
    const math::Quaterniond q(0, 0, this->yaw);
    const auto eye = math::Vector3d(this->pos.X(), this->pos.Y(), 0) +
      q.RotateVector(this->offset);
    const double pitch = std::atan2(eye.Z() - 1.1, -this->offset.X());
    Model(cam).SetWorldPoseCmd(_ecm,
        math::Pose3d(eye, math::Quaterniond(0, pitch, this->yaw)));
  }

  private: Entity Find(const std::string &_name, EntityComponentManager &_ecm)
  {
    auto it = this->cache.find(_name);
    if (it != this->cache.end()) return it->second;
    const Entity e = _ecm.EntityByComponents(components::Name(_name),
        components::Model());
    if (e != kNullEntity) this->cache[_name] = e;
    return e;
  }

  private: std::map<std::string, Entity> cache;
  private: std::map<uint64_t, std::vector<std::pair<std::string,
           math::Pose3d>>> script;
  private: std::string camera, target;
  private: math::Vector3d offset, pos;
  private: double yaw{0};
  private: bool init{false};
};
}  // namespace airmouse

IGNITION_ADD_PLUGIN(airmouse::SceneDirector, ignition::gazebo::System,
    ignition::gazebo::ISystemConfigure, ignition::gazebo::ISystemPreUpdate)
