#ifndef EXTERNALTOOLKITS_H
#define EXTERNALTOOLKITS_H

#include <kcmodule.h>

class KComboBox;
class KLineEdit;

class QWidget;
class QStringList;
class QVBoxLayout;

/**
 * System Settings module "External Toolkits".
 *
 * Kuaternity itself is Qt 4 (KQt) only, but the desktop has to coexist with
 * the host's modern GTK 3 / GTK 4 and Qt 5 / Qt 6 applications.  This module
 * configures their appearance:
 *
 *   - the GTK 2 / GTK 3 / GTK 4 widget themes, the colour scheme preference,
 *     the icon theme, the cursor theme and the font (written to ~/.gtkrc-2.0
 *     and ~/.config/gtk-3.0/settings.ini and gtk-4.0/settings.ini, plus
 *     gsettings when the host has it);
 *   - the Qt 5 and Qt 6 widget styles, the icon theme and the colour scheme
 *     (written to ~/.config/qt5ct/qt5ct.conf and ~/.config/qt6ct/qt6ct.conf,
 *     and to ~/.config/Kvantum/kvantum.kvconfig when kvantum is chosen).
 *
 * Nothing here links against Qt 5 or Qt 6: the module only writes their
 * configuration files and runs their small command line helpers.
 */
class ExternalToolkitsConfig : public KCModule
{
    Q_OBJECT

public:
    ExternalToolkitsConfig(QWidget *parent, const QVariantList &args);
    virtual ~ExternalToolkitsConfig();

    virtual void load();
    virtual void save();
    virtual void defaults();

public slots:
    void configChanged();

private:
    void buildGtkPage(QWidget *page);
    void buildQtPage(QWidget *page);

    void fillGtkThemes();
    static QStringList gtkThemeNames(int major);
    void fillQtStyles();
    void fillIconThemes();
    void fillColorSchemes();

    void loadGtkSettings();
    void loadQtSettings();
    void applyGtkSettings();
    void applyQtSettings();
    void syncGsettings();

    static QStringList themeDirs();
    static QStringList iconThemeDirs();
    static QString gtkIniPath(int major);
    static QString rc2Path();

    static QString iniValue(const QString &path, const QString &key);
    static void iniSet(const QString &path, const QString &group,
                       const QString &key, const QString &value);
    static void iniRemove(const QString &path, const QString &group,
                          const QString &key);
    static QString rcValue(const QString &path, const QString &key);
    static void rcSet(const QString &path, const QString &key,
                      const QString &value);

    QString qtctConfigPath(int major) const;

    KComboBox *mGtk2Theme;
    KComboBox *mGtk3Theme;
    KComboBox *mGtk4Theme;
    KComboBox *mColorPreference;
    KComboBox *mGtkIconTheme;
    KComboBox *mGtkCursorTheme;
    KLineEdit *mGtkFont;

    KComboBox *mQt5Style;
    KComboBox *mQt6Style;
    KComboBox *mQtIconTheme;
    KComboBox *mColorScheme;
};

#endif