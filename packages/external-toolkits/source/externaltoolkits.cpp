#include "externaltoolkits.h"

#include <QComboBox>
#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFileInfo>
#include <QGridLayout>
#include <QLabel>
#include <QLineEdit>
#include <QProcess>
#include <QStringList>
#include <QTabWidget>
#include <QTextStream>
#include <QVBoxLayout>

#include <KComboBox>
#include <KLineEdit>
#include <KLocalizedString>
#include <KPluginFactory>
#include <KStandardDirs>

// The plugin factory has to be declared before the first use of
// componentData() in the constructor below (the KDE 4 KCM pattern, see
// kwin/kcmkwin/kwincompositing/main.cpp).
K_PLUGIN_FACTORY(ExternalToolkitsConfigFactory,
                 registerPlugin<ExternalToolkitsConfig>();)
K_EXPORT_PLUGIN(ExternalToolkitsConfigFactory("kcm_externaltoolkits"))

static const char s_kcmName[] = "kcm_externaltoolkits";

ExternalToolkitsConfig::ExternalToolkitsConfig(QWidget *parent, const QVariantList &args)
    : KCModule(ExternalToolkitsConfigFactory::componentData(), parent)
    , mGtk2Theme(0)
    , mGtk3Theme(0)
    , mGtk4Theme(0)
    , mColorPreference(0)
    , mGtkIconTheme(0)
    , mGtkCursorTheme(0)
    , mGtkFont(0)
    , mQt5Style(0)
    , mQt6Style(0)
    , mQtIconTheme(0)
    , mColorScheme(0)
{
    setButtons(KCModule::Default | KCModule::Apply);

    QVBoxLayout *layout = new QVBoxLayout(this);
    QTabWidget *tabs = new QTabWidget(this);
    layout->addWidget(tabs);

    QWidget *gtkPage = new QWidget(tabs);
    tabs->addTab(gtkPage, i18n("GTK Themes"));
    buildGtkPage(gtkPage);

    QWidget *qtPage = new QWidget(tabs);
    tabs->addTab(qtPage, i18n("Qt 5 / Qt 6 Applications"));
    buildQtPage(qtPage);

    fillGtkThemes();
    fillQtStyles();
    fillIconThemes();
    fillColorSchemes();

    connect(mGtk2Theme, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mGtk3Theme, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mGtk4Theme, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mColorPreference, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mGtkIconTheme, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mGtkCursorTheme, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mGtkFont, SIGNAL(textChanged(QString)), this, SLOT(configChanged()));
    connect(mQt5Style, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mQt6Style, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mQtIconTheme, SIGNAL(activated(int)), this, SLOT(configChanged()));
    connect(mColorScheme, SIGNAL(activated(int)), this, SLOT(configChanged()));

    load();
}

ExternalToolkitsConfig::~ExternalToolkitsConfig()
{
}

void ExternalToolkitsConfig::buildGtkPage(QWidget *page)
{
    QGridLayout *grid = new QGridLayout(page);

    grid->addWidget(new QLabel(i18n("GTK2 theme:"), page), 0, 0);
    mGtk2Theme = new KComboBox(page);
    grid->addWidget(mGtk2Theme, 0, 1);

    grid->addWidget(new QLabel(i18n("GTK3 theme:"), page), 1, 0);
    mGtk3Theme = new KComboBox(page);
    grid->addWidget(mGtk3Theme, 1, 1);

    grid->addWidget(new QLabel(i18n("GTK4 theme:"), page), 2, 0);
    mGtk4Theme = new KComboBox(page);
    grid->addWidget(mGtk4Theme, 2, 1);

    grid->addWidget(new QLabel(i18n("Colour scheme preference:"), page), 3, 0);
    mColorPreference = new KComboBox(page);
    mColorPreference->addItem(i18n("Default"));
    mColorPreference->addItem(i18n("Prefer dark"));
    mColorPreference->addItem(i18n("Prefer light"));
    grid->addWidget(mColorPreference, 3, 1);

    grid->addWidget(new QLabel(i18n("Icon theme:"), page), 4, 0);
    mGtkIconTheme = new KComboBox(page);
    grid->addWidget(mGtkIconTheme, 4, 1);

    grid->addWidget(new QLabel(i18n("Cursor theme:"), page), 5, 0);
    mGtkCursorTheme = new KComboBox(page);
    grid->addWidget(mGtkCursorTheme, 5, 1);

    grid->addWidget(new QLabel(i18n("Font:"), page), 6, 0);
    mGtkFont = new KLineEdit(page);
    grid->addWidget(mGtkFont, 6, 1);

    grid->setRowStretch(7, 1);
}

void ExternalToolkitsConfig::buildQtPage(QWidget *page)
{
    QGridLayout *grid = new QGridLayout(page);

    grid->addWidget(new QLabel(i18n("Qt 5 widget style:"), page), 0, 0);
    mQt5Style = new KComboBox(page);
    grid->addWidget(mQt5Style, 0, 1);

    grid->addWidget(new QLabel(i18n("Qt 6 widget style:"), page), 1, 0);
    mQt6Style = new KComboBox(page);
    grid->addWidget(mQt6Style, 1, 1);

    grid->addWidget(new QLabel(i18n("Icon theme:"), page), 2, 0);
    mQtIconTheme = new KComboBox(page);
    grid->addWidget(mQtIconTheme, 2, 1);

    grid->addWidget(new QLabel(i18n("Colour scheme:"), page), 3, 0);
    mColorScheme = new KComboBox(page);
    grid->addWidget(mColorScheme, 3, 1);

    grid->setRowStretch(4, 1);
}

// List the themes that ship a gtk-<major>.0 directory, i.e. the ones that
// version of GTK can actually use.
QStringList ExternalToolkitsConfig::gtkThemeNames(int major)
{
    const QString marker = QString("gtk-%1.0").arg(major);
    QStringList names;
    foreach (const QString &dir, themeDirs()) {
        QDirIterator it(dir, QDir::Dirs | QDir::NoDotAndDotDot);
        while (it.hasNext()) {
            it.next();
            if (QFile::exists(it.filePath() + "/" + marker)) {
                names << it.fileName();
            }
        }
    }
    names.removeDuplicates();
    names.sort();
    return names;
}

void ExternalToolkitsConfig::fillGtkThemes()
{
    const int majors[3] = { 2, 3, 4 };
    KComboBox * const boxes[3] = { mGtk2Theme, mGtk3Theme, mGtk4Theme };
    for (int i = 0; i < 3; ++i) {
        KComboBox *box = boxes[i];
        box->clear();
        box->addItem(i18n("(system default)"), QString());
        const QStringList names = gtkThemeNames(majors[i]);
        foreach (const QString &name, names) {
            box->addItem(name, name);
        }
    }
}

void ExternalToolkitsConfig::fillQtStyles()
{
    const QString paths[2] = {
        QString("/usr/lib/qt/plugins/styles/"),
        QString("/usr/lib/qt6/plugins/styles/")
    };
    KComboBox * const boxes[2] = { mQt5Style, mQt6Style };
    for (int i = 0; i < 2; ++i) {
        KComboBox *box = boxes[i];
        box->clear();
        box->addItem(i18n("(system default)"), QString());
        QDir dir(paths[i]);
        const QStringList entries = dir.entryList(QStringList() << "*.so", QDir::Files);
        QStringList names;
        foreach (const QString &entry, entries) {
            QString name = entry;
            if (name.startsWith("lib")) {
                name = name.mid(3);
            }
            if (name.endsWith(".so")) {
                name = name.left(name.length() - 3);
            }
            if (!name.isEmpty()) {
                names << name;
            }
        }
        names.removeDuplicates();
        names.sort();
        foreach (const QString &name, names) {
            box->addItem(name, name);
        }
    }
}

void ExternalToolkitsConfig::fillIconThemes()
{
    QStringList names;
    foreach (const QString &dir, iconThemeDirs()) {
        QDirIterator it(dir, QDir::Dirs | QDir::NoDotAndDotDot);
        while (it.hasNext()) {
            it.next();
            if (QFile::exists(it.filePath() + "/index.theme")) {
                names << it.fileName();
            }
        }
    }
    names.removeDuplicates();
    names.sort();
    KComboBox * const boxes[2] = { mGtkIconTheme, mQtIconTheme };
    for (int i = 0; i < 2; ++i) {
        KComboBox *box = boxes[i];
        box->clear();
        foreach (const QString &name, names) {
            box->addItem(name, name);
        }
    }
}

void ExternalToolkitsConfig::fillColorSchemes()
{
    mColorScheme->clear();
    mColorScheme->addItem(i18n("Standard palette"), QString());
    const QString dir = QString("/opt/kuaternity/share/apps/color-schemes");
    QDir schemeDir(dir);
    const QStringList entries = schemeDir.entryList(QStringList() << "*.colors", QDir::Files);
    QStringList names;
    foreach (const QString &entry, entries) {
        QString name = entry;
        if (name.endsWith(".colors")) {
            name = name.left(name.length() - 7);
        }
        names << name;
    }
    names.removeDuplicates();
    names.sort();
    foreach (const QString &name, names) {
        mColorScheme->addItem(name, dir + "/" + name + ".colors");
    }
}

QStringList ExternalToolkitsConfig::themeDirs()
{
    QStringList dirs;
    dirs << QDir::homePath() + "/.themes";
    dirs << QDir::homePath() + "/.local/share/themes";
    dirs << "/usr/share/themes";
    dirs << "/opt/kuaternity/share/themes";
    return dirs;
}

QStringList ExternalToolkitsConfig::iconThemeDirs()
{
    QStringList dirs;
    dirs << QDir::homePath() + "/.icons";
    dirs << QDir::homePath() + "/.local/share/icons";
    dirs << "/usr/share/icons";
    dirs << "/opt/kuaternity/share/icons";
    return dirs;
}

QString ExternalToolkitsConfig::gtkIniPath(int major)
{
    return QDir::homePath() + QString("/.config/gtk-%1.0/settings.ini").arg(major);
}

QString ExternalToolkitsConfig::rc2Path()
{
    return QDir::homePath() + "/.gtkrc-2.0";
}

QString ExternalToolkitsConfig::qtctConfigPath(int major) const
{
    return QDir::homePath() + QString("/.config/qt%1ct/qt%2ct.conf").arg(major).arg(major);
}

// Read key=<value> from the [Settings] group of a GTK settings.ini file.
QString ExternalToolkitsConfig::iniValue(const QString &path, const QString &key)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return QString();
    }
    QTextStream in(&file);
    QString section;
    while (!in.atEnd()) {
        const QString line = in.readLine().trimmed();
        if (line.startsWith('[') && line.endsWith(']')) {
            section = line.mid(1, line.length() - 2);
            continue;
        }
        if (section != "Settings") {
            continue;
        }
        const int eq = line.indexOf('=');
        if (eq < 0) {
            continue;
        }
        if (line.left(eq).trimmed() == key) {
            return line.mid(eq + 1).trimmed();
        }
    }
    return QString();
}

static void writeLines(const QString &path, const QStringList &lines)
{
    QDir().mkpath(QFileInfo(path).absolutePath());
    QFile out(path);
    if (out.open(QIODevice::WriteOnly | QIODevice::Text)) {
        QTextStream stream(&out);
        foreach (const QString &line, lines) {
            stream << line << "\n";
        }
    }
}

static void writeKeyValue(const QString &path, const QString &group,
                          const QString &key, const QString &value)
{
    QFile file(path);
    QStringList lines;
    if (file.open(QIODevice::ReadOnly | QIODevice::Text)) {
        QTextStream in(&file);
        while (!in.atEnd()) {
            lines << in.readLine();
        }
        file.close();
    }

    // A group-less file (GTK2's ~/.gtkrc-2.0) has no [group] header at all:
    // just replace the key wherever it is, or append it.
    if (group.isEmpty()) {
        for (int i = 0; i < lines.count(); ++i) {
            const QString line = lines.at(i).trimmed();
            const int eq = line.indexOf('=');
            if (eq >= 0 && line.left(eq).trimmed() == key) {
                lines.replace(i, QString("%1=%2").arg(key, value));
                writeLines(path, lines);
                return;
            }
        }
        if (!lines.isEmpty() && !lines.last().trimmed().isEmpty()) {
            lines << QString();
        }
        lines << QString("%1=%2").arg(key, value);
        writeLines(path, lines);
        return;
    }

    const QString header = QString("[%1]").arg(group);
    int sectionStart = -1;
    int sectionEnd = lines.count();
    for (int i = 0; i < lines.count(); ++i) {
        const QString line = lines.at(i).trimmed();
        if (line.compare(header, Qt::CaseInsensitive) != 0) {
            continue;
        }
        sectionStart = i;
        for (int j = i + 1; j < lines.count(); ++j) {
            const QString candidate = lines.at(j).trimmed();
            if (candidate.startsWith('[') && candidate.endsWith(']')) {
                sectionEnd = j;
                break;
            }
        }
        break;
    }

    if (sectionStart < 0) {
        if (!lines.isEmpty() && !lines.last().trimmed().isEmpty()) {
            lines << QString();
        }
        lines << header;
        sectionStart = lines.count() - 1;
        sectionEnd = lines.count();
    }

    const QString entry = QString("%1=%2").arg(key, value);
    for (int i = sectionStart + 1; i < sectionEnd; ++i) {
        const QString line = lines.at(i);
        const int eq = line.indexOf('=');
        if (eq < 0) {
            continue;
        }
        if (line.left(eq).trimmed() == key) {
            lines.replace(i, entry);
            writeLines(path, lines);
            return;
        }
    }
    lines.insert(sectionStart + 1, entry);
    writeLines(path, lines);
}

// Set key=<value> inside [group], keeping every other line of the file.
void ExternalToolkitsConfig::iniSet(const QString &path, const QString &group,
                                    const QString &key, const QString &value)
{
    writeKeyValue(path, group, key, value);
}

void ExternalToolkitsConfig::iniRemove(const QString &path, const QString &group,
                                       const QString &key)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return;
    }
    QTextStream in(&file);
    QStringList lines;
    QString section;
    while (!in.atEnd()) {
        const QString line = in.readLine();
        const QString trimmed = line.trimmed();
        if (trimmed.startsWith('[') && trimmed.endsWith(']')) {
            section = trimmed.mid(1, trimmed.length() - 2);
            lines << line;
            continue;
        }
        const int eq = trimmed.indexOf('=');
        if (section == group && eq >= 0 && trimmed.left(eq).trimmed() == key) {
            continue;
        }
        lines << line;
    }
    file.close();
    writeLines(path, lines);
}

// Read key="value" from a GTK2 rc file.
QString ExternalToolkitsConfig::rcValue(const QString &path, const QString &key)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return QString();
    }
    QTextStream in(&file);
    while (!in.atEnd()) {
        const QString line = in.readLine().trimmed();
        const int eq = line.indexOf('=');
        if (eq < 0) {
            continue;
        }
        if (line.left(eq).trimmed() == key) {
            QString value = line.mid(eq + 1).trimmed();
            if (value.startsWith('"')) {
                value = value.mid(1);
            }
            if (value.endsWith('"')) {
                value = value.left(value.length() - 1);
            }
            return value;
        }
    }
    return QString();
}

void ExternalToolkitsConfig::rcSet(const QString &path, const QString &key,
                                   const QString &value)
{
    writeKeyValue(path, QString(), key, QString("\"%1\"").arg(value));
}

void ExternalToolkitsConfig::loadGtkSettings()
{
    const QString gtk2 = rcValue(rc2Path(), "gtk-theme-name");
    const QString gtk3 = iniValue(gtkIniPath(3), "gtk-theme-name");
    const QString gtk4 = iniValue(gtkIniPath(4), "gtk-theme-name");
    const QString icons = iniValue(gtkIniPath(3), "gtk-icon-theme-name");
    const QString cursors = iniValue(gtkIniPath(3), "gtk-cursor-theme-name");
    const QString font = iniValue(gtkIniPath(3), "gtk-font-name");
    const QString dark = iniValue(gtkIniPath(3), "gtk-application-prefer-dark-theme");
    const QString colourScheme = iniValue(gtkIniPath(4), "color-scheme");

    const int gtk2Index = mGtk2Theme->findData(gtk2);
    if (gtk2Index >= 0) {
        mGtk2Theme->setCurrentIndex(gtk2Index);
    }
    const int gtk3Index = mGtk3Theme->findData(gtk3);
    if (gtk3Index >= 0) {
        mGtk3Theme->setCurrentIndex(gtk3Index);
    }
    const int gtk4Index = mGtk4Theme->findData(gtk4);
    if (gtk4Index >= 0) {
        mGtk4Theme->setCurrentIndex(gtk4Index);
    }
    const int iconIndex = mGtkIconTheme->findData(icons);
    if (iconIndex >= 0) {
        mGtkIconTheme->setCurrentIndex(iconIndex);
    }
    const int cursorIndex = mGtkCursorTheme->findData(cursors);
    if (cursorIndex >= 0) {
        mGtkCursorTheme->setCurrentIndex(cursorIndex);
    }
    mGtkFont->setText(font.isEmpty() ? QString("Sans Serif, 10") : font);

    int preference = 0;
    if (colourScheme == "prefer-dark" || dark == "1") {
        preference = 1;
    } else if (colourScheme == "prefer-light") {
        preference = 2;
    }
    mColorPreference->setCurrentIndex(preference);
}

void ExternalToolkitsConfig::loadQtSettings()
{
    const QString style5 = iniValue(qtctConfigPath(5), "style");
    const QString style6 = iniValue(qtctConfigPath(6), "style");
    const QString icon5 = iniValue(qtctConfigPath(5), "icon_theme");
    const QString icon6 = iniValue(qtctConfigPath(6), "icon_theme");
    const QString scheme = iniValue(qtctConfigPath(5), "color_scheme");

    const int qt5Index = mQt5Style->findData(style5);
    if (qt5Index >= 0) {
        mQt5Style->setCurrentIndex(qt5Index);
    }
    const int qt6Index = mQt6Style->findData(style6);
    if (qt6Index >= 0) {
        mQt6Style->setCurrentIndex(qt6Index);
    }
    const QString icon = icon5.isEmpty() ? icon6 : icon5;
    const int iconIndex = mQtIconTheme->findData(icon);
    if (iconIndex >= 0) {
        mQtIconTheme->setCurrentIndex(iconIndex);
    }
    const int schemeIndex = mColorScheme->findData(scheme);
    mColorScheme->setCurrentIndex(schemeIndex >= 0 ? schemeIndex : 0);
}

void ExternalToolkitsConfig::applyGtkSettings()
{
    const QString gtk2 = mGtk2Theme->itemData(mGtk2Theme->currentIndex()).toString();
    const QString gtk3 = mGtk3Theme->itemData(mGtk3Theme->currentIndex()).toString();
    const QString gtk4 = mGtk4Theme->itemData(mGtk4Theme->currentIndex()).toString();
    const QString icons = mGtkIconTheme->currentText();
    const QString cursors = mGtkCursorTheme->currentText();
    const QString font = mGtkFont->text();
    const int preference = mColorPreference->currentIndex();

    if (!gtk2.isEmpty()) {
        rcSet(rc2Path(), "gtk-theme-name", gtk2);
    }
    if (!gtk3.isEmpty()) {
        iniSet(gtkIniPath(3), "Settings", "gtk-theme-name", gtk3);
    }
    if (!gtk4.isEmpty()) {
        iniSet(gtkIniPath(4), "Settings", "gtk-theme-name", gtk4);
    }
    iniSet(gtkIniPath(3), "Settings", "gtk-icon-theme-name", icons);
    iniSet(gtkIniPath(3), "Settings", "gtk-cursor-theme-name", cursors);
    iniSet(gtkIniPath(3), "Settings", "gtk-font-name", font);

    if (preference == 1) {
        iniSet(gtkIniPath(3), "Settings", "gtk-application-prefer-dark-theme", "1");
        iniSet(gtkIniPath(4), "Settings", "gtk-application-prefer-dark-theme", "1");
        iniSet(gtkIniPath(4), "Settings", "color-scheme", "prefer-dark");
    } else if (preference == 2) {
        iniSet(gtkIniPath(3), "Settings", "gtk-application-prefer-dark-theme", "0");
        iniSet(gtkIniPath(4), "Settings", "gtk-application-prefer-dark-theme", "0");
        iniSet(gtkIniPath(4), "Settings", "color-scheme", "prefer-light");
    } else {
        iniSet(gtkIniPath(3), "Settings", "gtk-application-prefer-dark-theme", "0");
        iniRemove(gtkIniPath(4), "Settings", "gtk-application-prefer-dark-theme");
        iniRemove(gtkIniPath(4), "Settings", "color-scheme");
    }
}

void ExternalToolkitsConfig::applyQtSettings()
{
    const QString qt5Style = mQt5Style->itemData(mQt5Style->currentIndex()).toString();
    const QString qt6Style = mQt6Style->itemData(mQt6Style->currentIndex()).toString();
    const QString icons = mQtIconTheme->currentText();
    const QString scheme = mColorScheme->itemData(mColorScheme->currentIndex()).toString();

    for (int major = 5; major <= 6; ++major) {
        const QString path = qtctConfigPath(major);
        const QString style = (major == 5) ? qt5Style : qt6Style;
        if (style.isEmpty()) {
            iniRemove(path, "Appearance", "style");
        } else {
            iniSet(path, "Appearance", "style", style);
        }
        iniSet(path, "Appearance", "icon_theme", icons);
        if (scheme.isEmpty()) {
            iniRemove(path, "Appearance", "color_scheme");
        } else {
            iniSet(path, "Appearance", "color_scheme", scheme);
        }
    }

    // kvantum keeps its own configuration file when it is the chosen style.
    if (qt5Style == "kvantum" || qt6Style == "kvantum") {
        iniSet(QDir::homePath() + "/.config/Kvantum/kvantum.kvconfig", "General",
               "theme", "Kvantum");
    }
}

void ExternalToolkitsConfig::syncGsettings()
{
    const QString gsettings = KStandardDirs::findExe("gsettings");
    if (gsettings.isEmpty()) {
        return;   // no gsettings on the host: nothing to sync
    }
    const QString gtk3 = mGtk3Theme->itemData(mGtk3Theme->currentIndex()).toString();
    const QString icons = mGtkIconTheme->currentText();
    const QString cursors = mGtkCursorTheme->currentText();
    const QString font = mGtkFont->text();
    const int preference = mColorPreference->currentIndex();
    const QString colourScheme = (preference == 1) ? QString("prefer-dark")
                                                   : QString("prefer-light");
    if (!gtk3.isEmpty()) {
        QProcess::execute(gsettings, QStringList() << "set" << "org.gnome.desktop.interface"
                                                   << "gtk-theme" << gtk3);
    }
    QProcess::execute(gsettings, QStringList() << "set" << "org.gnome.desktop.interface"
                                               << "color-scheme" << colourScheme);
    QProcess::execute(gsettings, QStringList() << "set" << "org.gnome.desktop.interface"
                                               << "icon-theme" << icons);
    QProcess::execute(gsettings, QStringList() << "set" << "org.gnome.desktop.interface"
                                               << "cursor-theme" << cursors);
    QProcess::execute(gsettings, QStringList() << "set" << "org.gnome.desktop.interface"
                                               << "font-name" << font);
}

void ExternalToolkitsConfig::load()
{
    loadGtkSettings();
    loadQtSettings();
}

void ExternalToolkitsConfig::save()
{
    applyGtkSettings();
    applyQtSettings();
    syncGsettings();
}

void ExternalToolkitsConfig::defaults()
{
    load();
}

void ExternalToolkitsConfig::configChanged()
{
    emit changed();
}

// (the plugin factory macros live at the top of this file, next to the
// includes, so componentData() is already declared above)
#include "externaltoolkits.kmoc"