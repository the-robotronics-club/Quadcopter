#include "mission_panel.hpp"

#include <QApplication>
#include <QDockWidget>
#include <QFile>
#include <QGridLayout>
#include <QGroupBox>
#include <QGuiApplication>
#include <QHeaderView>
#include <QJsonArray>
#include <QJsonDocument>
#include <QMainWindow>
#include <QPainter>
#include <QPixmap>
#include <QScreen>
#include <QStatusBar>
#include <QToolBar>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>
#include <cstdlib>

#include <pluginlib/class_list_macros.hpp>
#include <rviz_common/display_context.hpp>
#include <rviz_common/ros_integration/ros_node_abstraction_iface.hpp>

namespace airmouse_gcs
{
namespace
{
constexpr int kFps = 15;

QString buttonStyle(const QString & colour, const QString & text = "white")
{
  return QString(
    "QPushButton{background:%1;color:%2;border-radius:6px;padding:7px 6px;"
    "font-weight:700;font-size:13px;}"
    "QPushButton:pressed{background:#111;}"
    "QPushButton:disabled{background:#3a4048;color:#7c848e;}").arg(colour, text);
}

QString phaseColour(const QString & p)
{
  if (p == "ESTOP" || p == "ABORT" || p == "ABORTED") {return "#c62828";}
  if (p == "COMPLETE") {return "#2e7d32";}
  if (p == "READY") {return "#1565c0";}
  if (p == "PREFLIGHT" || p.isEmpty()) {return "#555d66";}
  if (p == "RETURN" || p == "EXIT" || p == "LAND") {return "#b26a00";}
  return "#00796b";
}
}  // namespace

MissionPanel::MissionPanel(QWidget * parent)
: rviz_common::Panel(parent)
{
  setStyleSheet(
    "QWidget{background:#1c2127;color:#e6e9ed;font-size:12px;}"
    "QGroupBox{border:1px solid #39414b;border-radius:6px;margin-top:15px;padding-top:2px;}"
    "QGroupBox::title{subcontrol-origin:margin;subcontrol-position:top left;left:4px;color:#9aa5b1;}"
    "QTableWidget,QListWidget{background:#14181d;border:none;}"
    "QHeaderView::section{background:#262d35;color:#9aa5b1;border:none;padding:3px;}"
    "QProgressBar{border:1px solid #39414b;border-radius:4px;text-align:center;height:16px;"
    "background:#14181d;}QProgressBar::chunk{background:#00897b;}");

  auto * root = new QVBoxLayout(this);
  root->setContentsMargins(8, 6, 8, 6);
  root->setSpacing(4);

  phase_ = new QLabel("NO LINK");
  phase_->setAlignment(Qt::AlignCenter);
  reason_ = new QLabel("waiting for the drone");
  reason_->setAlignment(Qt::AlignCenter);
  reason_->setStyleSheet("color:#b8c1cb;");
  reason_->setWordWrap(true);
  root->addWidget(phase_);
  root->addWidget(reason_);

  auto * top = new QHBoxLayout;
  clock_ = new QLabel("00:00 / 30:00");
  clock_->setStyleSheet("font-size:22px;font-weight:700;");
  link_ = new QLabel("LINK --");
  link_->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
  top->addWidget(clock_);
  top->addWidget(link_);
  root->addLayout(top);

  auto * controls = new QGroupBox("Operator controls");
  auto * cg = new QGridLayout(controls);
  start_ = new QPushButton("START MISSION");
  start_->setStyleSheet(buttonStyle("#2e7d32"));
  recall_ = new QPushButton("RECALL TO EXIT");
  recall_->setStyleSheet(buttonStyle("#1565c0"));
  recall_->setToolTip("Stop searching, fly back along the mapped route and land on the pad");
  abort_ = new QPushButton("STOP / LAND NOW");
  abort_->setStyleSheet(buttonStyle("#e08a00", "#111"));
  abort_->setToolTip("Abort the mission and land on the spot");
  estop_ = new QPushButton("EMERGENCY STOP");
  estop_->setStyleSheet(buttonStyle("#c62828"));
  estop_->setToolTip("Cut the motors immediately. Press twice within 2 seconds.");
  cg->addWidget(start_, 0, 0, 1, 2);
  cg->addWidget(recall_, 1, 0);
  cg->addWidget(abort_, 1, 1);
  cg->addWidget(estop_, 2, 0, 1, 2);
  root->addWidget(controls);

  auto * state = new QGroupBox("Mission status");
  auto * sg = new QGridLayout(state);
  progress_ = new QProgressBar;
  progress_->setRange(0, 1000);
  progress_->setFormat("arena explored %p%");
  battery_ = new QProgressBar;
  battery_->setRange(0, 100);
  battery_->setFormat("battery %p%");
  sg->addWidget(progress_, 0, 0, 1, 4);
  sg->addWidget(battery_, 1, 0, 1, 4);
  cell_ = field(sg, 2, 0, "Grid");
  altitude_ = field(sg, 2, 2, "Altitude");
  speed_ = field(sg, 3, 0, "Speed");
  distance_ = field(sg, 3, 2, "Flown");
  mapped_ = field(sg, 4, 0, "Mapped");
  searched_ = field(sg, 4, 2, "Searched");
  slam_ = field(sg, 5, 0, "SLAM");
  mode_ = field(sg, 5, 2, "Autopilot");
  root->addWidget(state);

  auto * people = new QGroupBox("Survivors located");
  auto * pl = new QVBoxLayout(people);
  table_ = new QTableWidget(0, 4);
  table_->setHorizontalHeaderLabels({"ID", "Grid", "x, y [m]", "Conf."});
  table_->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
  table_->verticalHeader()->hide();
  table_->verticalHeader()->setDefaultSectionSize(19);
  table_->setEditTriggers(QAbstractItemView::NoEditTriggers);
  table_->setSelectionMode(QAbstractItemView::NoSelection);
  table_->setFixedHeight(140);
  pl->addWidget(table_);
  root->addWidget(people);

  auto * events = new QGroupBox("Event log");
  auto * el = new QVBoxLayout(events);
  for (QLayout * l : {static_cast<QLayout *>(cg), static_cast<QLayout *>(sg),
      static_cast<QLayout *>(pl), static_cast<QLayout *>(el)})
  {
    l->setContentsMargins(8, 4, 8, 6);
    l->setSpacing(4);
  }
  log_ = new QListWidget;
  log_->setWordWrap(true);
  log_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  log_->setMinimumHeight(44);
  el->addWidget(log_);
  root->addWidget(events, 1);

  connect(start_, &QPushButton::clicked, this, [this] {send("START");});
  connect(recall_, &QPushButton::clicked, this, [this] {send("RECALL");});
  connect(abort_, &QPushButton::clicked, this, [this] {send("ABORT");});
  connect(estop_, &QPushButton::clicked, this, &MissionPanel::onEstop);

  // Unattended runs: the panel presses its own START button once READY.
  const char * a = std::getenv("AIRMOUSE_AUTOSTART");
  autostart_ = a && std::string(a) == "1";
}

MissionPanel::~MissionPanel()
{
  if (ffmpeg_) {
    ffmpeg_->closeWriteChannel();
    ffmpeg_->waitForFinished(8000);
  }
}

QLabel * MissionPanel::field(QGridLayout * grid, int row, int col, const QString & name)
{
  auto * n = new QLabel(name);
  n->setStyleSheet("color:#9aa5b1;");
  auto * v = new QLabel("--");
  v->setStyleSheet("font-weight:600;");
  grid->addWidget(n, row, col);
  grid->addWidget(v, row, col + 1);
  return v;
}

void MissionPanel::onInitialize()
{
  node_ = getDisplayContext()->getRosNodeAbstraction().lock()->get_raw_node();
  command_pub_ = node_->create_publisher<std_msgs::msg::String>("/gcs/command", 10);
  heartbeat_pub_ = node_->create_publisher<std_msgs::msg::Empty>("/gcs/heartbeat", 10);
  status_sub_ = node_->create_subscription<std_msgs::msg::String>(
    "/airmouse/status", 10,
    [this](std_msgs::msg::String::ConstSharedPtr m) {
      // RViz spins its node in the GUI thread, but do not rely on it.
      const auto s = m->data;
      QMetaObject::invokeMethod(this, [this, s] {onStatus(s);}, Qt::QueuedConnection);
    });

  connect(&heartbeat_, &QTimer::timeout, this, [this] {
      heartbeat_pub_->publish(std_msgs::msg::Empty());
    });
  heartbeat_.start(500);
  connect(&refresh_, &QTimer::timeout, this, &MissionPanel::refresh);
  refresh_.start(200);
  refresh();
  QTimer::singleShot(1200, this, &MissionPanel::arrangeWindow);

  if (const char * path = std::getenv("AIRMOUSE_RVIZ_RECORD")) {
    clock_sub_ = node_->create_subscription<rosgraph_msgs::msg::Clock>(
      "/clock", rclcpp::QoS(1).best_effort(),
      [this](rosgraph_msgs::msg::Clock::ConstSharedPtr c) {
        sim_time_ = c->clock.sec + c->clock.nanosec * 1e-9;
      });
    setProperty("record_path", QString(path));
    connect(&record_, &QTimer::timeout, this, &MissionPanel::grabFrame);
    QTimer::singleShot(3000, this, [this] {record_.start(15);});
  }
}

void MissionPanel::send(const std::string & command)
{
  std_msgs::msg::String m;
  m.data = command;
  command_pub_->publish(m);
}

void MissionPanel::onEstop()
{
  if (estop_armed_.isValid() && estop_armed_.elapsed() < 2000) {
    send("ESTOP");
    estop_armed_.invalidate();
    estop_->setText("EMERGENCY STOP");
    return;
  }
  estop_armed_.start();
  estop_->setText("PRESS AGAIN TO CUT MOTORS");
}

void MissionPanel::onStatus(const std::string & json)
{
  status_ = QJsonDocument::fromJson(QByteArray::fromStdString(json)).object();
  status_age_.start();
  if (autostart_ && status_["phase"].toString() == "READY") {
    autostart_ = false;
    start_->setDown(true);
    QTimer::singleShot(1500, this, [this] {
        start_->setDown(false);
        send("START");
      });
  }
}

void MissionPanel::refresh()
{
  if (estop_armed_.isValid() && estop_armed_.elapsed() > 2000) {
    estop_armed_.invalidate();
    estop_->setText("EMERGENCY STOP");
  }
  const bool live = status_age_.isValid() && status_age_.elapsed() < 2500;
  const QString phase = status_["phase"].toString();
  link_->setText(live ? "LINK OK" : "LINK LOST");
  link_->setStyleSheet(QString("font-weight:700;color:%1;").arg(live ? "#66bb6a" : "#ef5350"));
  phase_->setText(phase.isEmpty() ? "NO LINK" : phase);
  phase_->setStyleSheet(
    QString("font-size:18px;font-weight:800;padding:4px;border-radius:6px;background:%1;")
    .arg(phaseColour(phase)));

  static const QStringList airborne{"TAKEOFF", "ENTER", "EXPLORE", "RETURN", "EXIT", "LAND"};
  start_->setEnabled(live && phase == "READY");
  recall_->setEnabled(live && (phase == "TAKEOFF" || phase == "ENTER" || phase == "EXPLORE"));
  abort_->setEnabled(live && airborne.contains(phase));
  estop_->setEnabled(!phase.isEmpty());
  if (phase.isEmpty()) {return;}

  reason_->setText(status_["reason"].toString());
  const int t = static_cast<int>(status_["time"].toDouble());
  const int lim = static_cast<int>(status_["limit"].toDouble());
  clock_->setText(QString("%1:%2 / %3:00").arg(t / 60, 2, 10, QChar('0'))
    .arg(t % 60, 2, 10, QChar('0')).arg(lim / 60));
  progress_->setValue(static_cast<int>(status_["progress"].toDouble() * 1000));
  const int bat = static_cast<int>(std::lround(status_["battery"].toDouble() * 100));
  battery_->setValue(bat);
  battery_->setStyleSheet(
    QString("QProgressBar::chunk{background:%1;}").arg(bat < 25 ? "#c62828" : "#558b2f"));
  const auto pose = status_["pose"].toArray();
  cell_->setText(status_["cell"].toString());
  altitude_->setText(QString("%1 m").arg(pose.at(2).toDouble(), 0, 'f', 2));
  speed_->setText(QString("%1 m/s").arg(status_["speed"].toDouble(), 0, 'f', 2));
  distance_->setText(QString("%1 m").arg(status_["distance"].toDouble(), 0, 'f', 0));
  mapped_->setText(QString("%1 cells").arg(status_["mapped"].toInt()));
  searched_->setText(QString("%1 cells").arg(status_["searched"].toInt()));
  slam_->setText(QString("%1 %").arg(status_["slam_quality"].toDouble() * 100, 0, 'f', 0));
  mode_->setText(status_["armed"].toBool() ?
    (status_["offboard"].toBool() ? "AUTONOMOUS" : "AUTO LAND") : "DISARMED");

  const auto people = status_["survivors"].toArray();
  table_->setRowCount(people.size());
  for (int i = 0; i < people.size(); ++i) {
    const auto p = people[i].toObject();
    const QStringList text{
      QString("S%1").arg(p["id"].toInt()), p["grid"].toString(),
      QString("%1, %2").arg(p["x"].toDouble(), 0, 'f', 1).arg(p["y"].toDouble(), 0, 'f', 1),
      QString("%1").arg(p["confidence"].toDouble(), 0, 'f', 2)};
    for (int c = 0; c < 4; ++c) {
      auto * it = table_->item(i, c);
      if (!it) {
        it = new QTableWidgetItem;
        it->setTextAlignment(Qt::AlignCenter);
        table_->setItem(i, c, it);
      }
      it->setText(text[c]);
    }
  }

  QStringList lines;
  for (const auto & e : status_["events"].toArray()) {
    const int s = static_cast<int>(e.toArray().at(0).toDouble());
    lines << QString("%1:%2  %3").arg(s / 60, 2, 10, QChar('0')).arg(s % 60, 2, 10, QChar('0'))
      .arg(e.toArray().at(1).toString());
  }
  if (lines.join("\n") != log_last_) {
    log_last_ = lines.join("\n");
    log_->clear();
    log_->addItems(lines);
    log_->scrollToBottom();
  }
}

/// Give the window the ground-station layout: map in the centre, camera and
/// mission control on the right, RViz's editing panels hidden.
void MissionPanel::arrangeWindow()
{
  auto * mw = qobject_cast<QMainWindow *>(window());
  if (!mw) {return;}
  const QRect room = QGuiApplication::primaryScreen()->availableGeometry();
  const QSize size(std::min(1440, room.width()), std::min(1000, room.height() - (room.height() > 1000 ? 40 : 0)));
  mw->resize(size);
  if (size == room.size()) {mw->move(room.topLeft());}

  QDockWidget * mine = nullptr, * camera = nullptr;
  for (auto * d : mw->findChildren<QDockWidget *>()) {
    if (d->isAncestorOf(this)) {
      mine = d;
    } else if (d->windowTitle().contains("Camera", Qt::CaseInsensitive)) {
      camera = d;
    } else {
      d->hide();
    }
  }
  if (mine) {
    mw->addDockWidget(Qt::RightDockWidgetArea, mine);
    mine->show();
  }
  if (camera && mine) {
    camera->setFloating(false);
    mw->addDockWidget(Qt::RightDockWidgetArea, camera);
    camera->show();
    mw->splitDockWidget(camera, mine, Qt::Vertical);
    mw->resizeDocks({camera, mine}, {430, 430}, Qt::Horizontal);
    mw->resizeDocks({camera, mine}, {250, 680}, Qt::Vertical);
  }
  for (auto * t : mw->findChildren<QToolBar *>()) {t->hide();}
  mw->setWindowTitle("NIDAR AirMouse - Ground Control Station");
}

void MissionPanel::grabFrame()
{
  if (sim_time_ < 0) {return;}
  const auto idx = static_cast<long long>(std::floor(sim_time_ * kFps));
  if (next_frame_ >= 0 && idx < next_frame_) {return;}

  QWidget * w = window();
  const QPixmap shot = QGuiApplication::primaryScreen()->grabWindow(w->winId());
  if (shot.isNull()) {return;}
  QImage img = shot.toImage().convertToFormat(QImage::Format_RGB888);
  if (!ffmpeg_) {
    frame_size_ = QSize(img.width() & ~1, img.height() & ~1);
    const QString path = property("record_path").toString();
    QFile meta(path + ".start");
    if (meta.open(QIODevice::WriteOnly)) {meta.write(QByteArray::number(idx));}
    ffmpeg_ = new QProcess(this);
    ffmpeg_->setStandardOutputFile(QProcess::nullDevice());
    ffmpeg_->setStandardErrorFile(QProcess::nullDevice());
    ffmpeg_->start("ffmpeg", {"-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", QString("%1x%2").arg(frame_size_.width()).arg(frame_size_.height()),
        "-r", QString::number(kFps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+frag_keyframe+empty_moov", path});
    next_frame_ = idx;
  }
  if (img.size() != frame_size_) {
    img = img.scaled(frame_size_, Qt::IgnoreAspectRatio, Qt::SmoothTransformation)
      .convertToFormat(QImage::Format_RGB888);
  }
  // One output frame per 1/15 s of simulated time, repeating if we were slow.
  for (; next_frame_ <= idx; ++next_frame_) {
    for (int y = 0; y < img.height(); ++y) {
      ffmpeg_->write(reinterpret_cast<const char *>(img.constScanLine(y)), img.width() * 3);
    }
  }
}
}  // namespace airmouse_gcs

PLUGINLIB_EXPORT_CLASS(airmouse_gcs::MissionPanel, rviz_common::Panel)
