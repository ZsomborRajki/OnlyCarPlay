#pragma once

typedef unsigned short qt_wchar;

class QEvent;
class QTimerEvent { public: int timerId() const; };
class QChildEvent;
class QMetaMethod;
class QObject;

namespace Qt {
enum ConnectionType { AutoConnection, DirectConnection, QueuedConnection };
enum TimerType { PreciseTimer, CoarseTimer, VeryCoarseTimer };
enum GlobalColor { transparent = 19 };
}

class QString {
public:
  ~QString();
  static QString fromWCharArray(const qt_wchar *s, int size);
  void *d;
};

class QUrl {
public:
  ~QUrl();
  static QUrl fromLocalFile(const QString &file);
  void *d;
};

struct QMetaObject {
  enum Call { InvokeMetaMethod, ReadProperty, WriteProperty, ResetProperty, QueryPropertyDesignable };
  class Connection {
  public:
    ~Connection();
    void *d_ptr;
  };
  static void activate(QObject *sender, const QMetaObject *m, int signal, void **args);
  typedef void (*StaticMetacall)(QObject *, Call, int, void **);
  struct {
    const QMetaObject *superdata;
    const void *stringdata;
    const unsigned *data;
    StaticMetacall static_metacall;
    const QMetaObject **relatedMetaObjects;
    void *extradata;
  } d;
};

struct QByteArrayData {
  int ref;
  int size;
  unsigned alloc;
  int offset;
};

class QVariant {
public:
  QVariant(int v);
  ~QVariant();
private:
  alignas(8) char d[16];
};

class QObject {
public:
  virtual const QMetaObject *metaObject() const;
  virtual void *qt_metacast(const char *name);
  virtual int qt_metacall(QMetaObject::Call call, int id, void **args);
  explicit QObject(QObject *parent);
  virtual ~QObject();
  virtual bool event(QEvent *e);
  virtual bool eventFilter(QObject *watched, QEvent *e);
  static QMetaObject::Connection connect(const QObject *sender, const char *signal, const QObject *receiver,
                                         const char *member, Qt::ConnectionType type);
  int startTimer(int interval, Qt::TimerType type);
  void killTimer(int id);
  bool setProperty(const char *name, const QVariant &value);
protected:
  virtual void timerEvent(QTimerEvent *e);
  virtual void childEvent(QChildEvent *e);
  virtual void customEvent(QEvent *e);
  virtual void connectNotify(const QMetaMethod &signal);
  virtual void disconnectNotify(const QMetaMethod &signal);
  void *d_ptr;
};

class QSurfaceFormat {
public:
  ~QSurfaceFormat();
  void setSamples(int n);
  void *d;
};

class QColor {
public:
  QColor(Qt::GlobalColor c);
private:
  char d[16];
};

class QWindow {
public:
  void show();
  void hide();
  void requestActivate();
  void resize(int w, int h);
  QSurfaceFormat requestedFormat() const;
  void setFormat(const QSurfaceFormat &f);
};

class QQuickItem;
class QQuickWindow {
public:
  void setColor(const QColor &c);
  void setClearBeforeRendering(bool on);
  void update();
};

class QQuickView {
public:
  enum ResizeMode { SizeViewToRootObject, SizeRootObjectToView };
  explicit QQuickView(QWindow *parent);
  void setSource(const QUrl &url);
  void setResizeMode(ResizeMode mode);
  QQuickItem *rootObject() const;
  QQuickWindow *quickWindow() { return reinterpret_cast<QQuickWindow *>(this); }
  QWindow *window() { return reinterpret_cast<QWindow *>(this); }
  QObject *object() { return reinterpret_cast<QObject *>(this); }
};

class QGuiApplication {
public:
  QGuiApplication(int &argc, char **argv, int flags);
  static int exec();
};

struct SystemUI_StartUpInfo {
  unsigned isResume, appCategory, audioPriority, reserved;
};

struct SystemUI_LayoutInfo {
  int x, y, width, height, secondaryX, secondaryY;
  unsigned layoutState;
};

class QIVIBuiltInSystemUI {
public:
  enum PausingResult { PausingResultCapture = 0, PausingResultNoCapture = 1 };
  enum DrawingResult { DrawingResultFirstDrawCompleted = 0, DrawingResultNoDraw = 1 };
  QIVIBuiltInSystemUI();
  SystemUI_StartUpInfo requestGetStartUpInformation() const;
  SystemUI_LayoutInfo getWidgetAttribute() const;
  void requestSwitchImageOperationOnTile(bool enabled);
  void requestFullScreenView() const;
  void reportWillSetWidgetStateCompleted(PausingResult result) const;
  void reportDidSetWidgetStateCompleted(DrawingResult result) const;
  QObject *object() { return reinterpret_cast<QObject *>(this); }
};

inline void *operator new(unsigned int, void *p) { return p; }

extern const QMetaObject *const qobject_meta_import __asm__("__imp_?staticMetaObject@QObject@@2UQMetaObject@@B");

class Shell;
Shell *shell_create(QQuickView *view);
bool shell_attach_qml(Shell *shell);
bool shell_use_plain_surface(void);
