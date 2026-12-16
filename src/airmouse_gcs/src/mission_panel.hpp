#pragma once
#include <QElapsedTimer>
#include <QGridLayout>
#include <QJsonObject>
#include <QLabel>
#include <QListWidget>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QTableWidget>
#include <QTimer>

#include <memory>
#include <string>

#include <rclcpp/rclcpp.hpp>
#include <rosgraph_msgs/msg/clock.hpp>
#include <rviz_common/panel.hpp>
#include <std_msgs/msg/empty.hpp>
#include <std_msgs/msg/string.hpp>

namespace airmouse_gcs
{
/// The single operator interface of the mission.
///
/// The rulebook lets the operator start the mission and trigger safety
/// functions, nothing else, so those are the only buttons here.  The panel
/// also sends the GCS heartbeat: closing it, or losing the link, makes the
/// drone return on its own.
class MissionPanel : public rviz_common::Panel
{
  Q_OBJECT

public:
  explicit MissionPanel(QWidget * parent = nullptr);
  ~MissionPanel() override;
  void onInitialize() override;

private Q_SLOTS:
  void onEstop();
  void refresh();
  void arrangeWindow();
  void grabFrame();

private:
  void send(const std::string & command);
  void onStatus(const std::string & json);
  QLabel * field(QGridLayout * grid, int row, int col, const QString & name);

  rclcpp::Node::SharedPtr node_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr command_pub_;
  rclcpp::Publisher<std_msgs::msg::Empty>::SharedPtr heartbeat_pub_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr status_sub_;
  rclcpp::Subscription<rosgraph_msgs::msg::Clock>::SharedPtr clock_sub_;

  QJsonObject status_;
  QElapsedTimer status_age_, estop_armed_;
  QTimer heartbeat_, refresh_, record_;
  bool autostart_{false}, mute_heartbeat_{false};

  QLabel * phase_, * reason_, * clock_, * link_;
  QLabel * cell_, * altitude_, * speed_, * distance_, * slam_, * mode_, * mapped_, * searched_;
  QProgressBar * progress_, * battery_;
  QPushButton * start_, * recall_, * abort_, * estop_;
  QTableWidget * table_;
  QListWidget * log_;
  QString log_last_;

  // Optional screen recording, paced by simulated time (AIRMOUSE_RVIZ_RECORD)
  QProcess * ffmpeg_{nullptr};
  QSize frame_size_;
  QImage frame_;
  double sim_time_{-1};
  long long next_frame_{-1};
};
}  // namespace airmouse_gcs
