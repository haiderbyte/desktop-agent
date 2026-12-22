; سكربت Inno Setup لتثبيت DazaiDesktop 4.2
; نافذة التطبيق بمحرك WebView2 المدمج في ويندوز 10/11 (يُحزم داخل الـexe عبر pywebview)،
; وإن لم يتوفر WebView2 يرجع التطبيق تلقائيًا لنافذة Edge --app. لا ملفات إضافية مطلوبة.
#define MyAppName "DazaiDesktop"
#define MyAppVersion "4.2.0"
; pywebview/pythonnet وملفات WebView2 المجمّعة داخل DazaiDesktop.exe
#define MyAppPublisher "haiderbyte"
#define MyAppExeName "DazaiDesktop.exe"

[Setup]
AppId={{8E3F0B2A-2C4F-4E8C-9A21-6C9E7D5B4A10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\DazaiDesktop
DefaultGroupName=DazaiDesktop
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=DazaiDesktop-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[Tasks]
Name: "desktopicon"; Description: "إنشاء اختصار على سطح المكتب"; GroupDescription: "اختصارات:"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; IconFilename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "تشغيل {#MyAppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
