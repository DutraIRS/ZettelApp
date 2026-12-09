; Inno Setup 6 script for the ZettelApp installer.
; Build with packaging/build.ps1, or: ISCC.exe /DAppVersion=1.4.0 packaging\installer.iss
;
; - Installs per user by default (no administrator rights; %LOCALAPPDATA%\Programs\ZettelApp),
;   with the standard option to install for all users instead.
; - Shows a language picker preselected with the Windows display language and, on the first
;   install, stores the choice in HKCU\Software\ZettelApp\ZettelApp\ui\language for the app.
;   Updates keep the language picked in the app's Options.
; - The uninstaller offers, unticked, to delete settings, saved API keys, logs, cache, backups
;   and the notes of every vault the app has used (only the files ZettelApp created). Unticked,
;   notes are never removed.

#ifndef AppVersion
  #define AppVersion "1.6.2"
#endif

[Setup]
AppId={{6B1E3C2A-7D45-4F0B-9E3D-2C8A5F1B7E44}
AppName=ZettelApp
AppVersion={#AppVersion}
AppVerName=ZettelApp {#AppVersion}
AppPublisher=ZettelApp contributors
AppPublisherURL=https://dutrairs.github.io/ZettelApp/
AppSupportURL=https://github.com/DutraIRS/ZettelApp/issues
AppUpdatesURL=https://github.com/DutraIRS/ZettelApp/releases
VersionInfoVersion={#AppVersion}
VersionInfoDescription=ZettelApp Setup
DefaultDirName={autopf}\ZettelApp
DefaultGroupName=ZettelApp
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19044
OutputDir=..\dist
OutputBaseFilename=ZettelApp-Setup
SetupIconFile=..\zettelapp\resources\icon.ico
UninstallDisplayIcon={app}\ZettelApp.exe
UninstallDisplayName=ZettelApp
LicenseFile=..\LICENSE
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
ShowLanguageDialog=yes
LanguageDetectionMethod=uilanguage

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "dutch"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "catalan"; MessagesFile: "compiler:Languages\Catalan.isl"
Name: "czech"; MessagesFile: "compiler:Languages\Czech.isl"
Name: "danish"; MessagesFile: "compiler:Languages\Danish.isl"
Name: "finnish"; MessagesFile: "compiler:Languages\Finnish.isl"
Name: "hebrew"; MessagesFile: "compiler:Languages\Hebrew.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "norwegian"; MessagesFile: "compiler:Languages\Norwegian.isl"
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "slovak"; MessagesFile: "compiler:Languages\Slovak.isl"
Name: "slovenian"; MessagesFile: "compiler:Languages\Slovenian.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "ukrainian"; MessagesFile: "compiler:Languages\Ukrainian.isl"

[CustomMessages]
RegisterLinks=Open zettelapp:// links (used on Anki cards) with ZettelApp
brazilianportuguese.RegisterLinks=Abrir links zettelapp:// (usados nos cartões do Anki) com o ZettelApp
portuguese.RegisterLinks=Abrir ligações zettelapp:// (usadas nos cartões do Anki) com o ZettelApp
spanish.RegisterLinks=Abrir enlaces zettelapp:// (usados en las tarjetas de Anki) con ZettelApp
french.RegisterLinks=Ouvrir les liens zettelapp:// (utilisés sur les cartes Anki) avec ZettelApp
german.RegisterLinks=zettelapp://-Links (auf Anki-Karten) mit ZettelApp öffnen
italian.RegisterLinks=Apri i link zettelapp:// (usati nelle schede di Anki) con ZettelApp
dutch.RegisterLinks=zettelapp://-koppelingen (op Anki-kaarten) openen met ZettelApp
russian.RegisterLinks=Открывать ссылки zettelapp:// (используются в карточках Anki) в ZettelApp
japanese.RegisterLinks=zettelapp:// リンク (Anki のカードで使用) を ZettelApp で開く
korean.RegisterLinks=zettelapp:// 링크(Anki 카드에서 사용)를 ZettelApp으로 열기
arabic.RegisterLinks=فتح روابط zettelapp:// (المستخدمة في بطاقات Anki) باستخدام ZettelApp
SemanticSearch=Set up semantic search (downloads a 135 MB language model from Hugging Face the first time ZettelApp starts)
brazilianportuguese.SemanticSearch=Configurar a busca semântica (baixa um modelo de linguagem de 135 MB do Hugging Face na primeira vez que o ZettelApp abrir)
portuguese.SemanticSearch=Configurar a pesquisa semântica (transfere um modelo de linguagem de 135 MB do Hugging Face na primeira vez que o ZettelApp abrir)
spanish.SemanticSearch=Configurar la búsqueda semántica (descarga un modelo de lenguaje de 135 MB desde Hugging Face la primera vez que se abra ZettelApp)
french.SemanticSearch=Configurer la recherche sémantique (télécharge un modèle de langue de 135 Mo depuis Hugging Face au premier démarrage de ZettelApp)
german.SemanticSearch=Semantische Suche einrichten (lädt beim ersten Start von ZettelApp ein 135 MB großes Sprachmodell von Hugging Face herunter)
italian.SemanticSearch=Configura la ricerca semantica (scarica un modello linguistico di 135 MB da Hugging Face al primo avvio di ZettelApp)
dutch.SemanticSearch=Semantisch zoeken instellen (downloadt bij de eerste start van ZettelApp een taalmodel van 135 MB van Hugging Face)
russian.SemanticSearch=Настроить семантический поиск (при первом запуске ZettelApp скачивает языковую модель 135 МБ с Hugging Face)
japanese.SemanticSearch=意味検索を設定する (ZettelApp の初回起動時に Hugging Face から 135 MB の言語モデルをダウンロード)
korean.SemanticSearch=의미 검색 설정(ZettelApp을 처음 시작할 때 Hugging Face에서 135MB 언어 모델을 다운로드)
arabic.SemanticSearch=إعداد البحث الدلالي (ينزّل نموذجًا لغويًا بحجم 135 ميغابايت من Hugging Face عند أول تشغيل لـ ZettelApp)
SearchGroup=Search:
brazilianportuguese.SearchGroup=Busca:
portuguese.SearchGroup=Pesquisa:
spanish.SearchGroup=Búsqueda:
french.SearchGroup=Recherche :
german.SearchGroup=Suche:
italian.SearchGroup=Ricerca:
dutch.SearchGroup=Zoeken:
russian.SearchGroup=Поиск:
japanese.SearchGroup=検索:
korean.SearchGroup=검색:
arabic.SearchGroup=البحث:
Integration=Integration:
brazilianportuguese.Integration=Integração:
portuguese.Integration=Integração:
spanish.Integration=Integración:
french.Integration=Intégration :
german.Integration=Integration:
italian.Integration=Integrazione:
dutch.Integration=Integratie:
russian.Integration=Интеграция:
japanese.Integration=連携:
korean.Integration=통합:
arabic.Integration=التكامل:
; The uninstaller's "delete my data" question (other languages use the English text).
DeleteDataTitle=Uninstall ZettelApp
brazilianportuguese.DeleteDataTitle=Desinstalar o ZettelApp
portuguese.DeleteDataTitle=Desinstalar o ZettelApp
spanish.DeleteDataTitle=Desinstalar ZettelApp
french.DeleteDataTitle=Désinstaller ZettelApp
german.DeleteDataTitle=ZettelApp deinstallieren
italian.DeleteDataTitle=Disinstalla ZettelApp
dutch.DeleteDataTitle=ZettelApp verwijderen
russian.DeleteDataTitle=Удаление ZettelApp
japanese.DeleteDataTitle=ZettelApp のアンインストール
korean.DeleteDataTitle=ZettelApp 제거
arabic.DeleteDataTitle=إلغاء تثبيت ZettelApp
DeleteDataCheck=Also &delete my ZettelApp settings and data
brazilianportuguese.DeleteDataCheck=&Apagar também minhas configurações e dados do ZettelApp
portuguese.DeleteDataCheck=&Eliminar também as minhas definições e dados do ZettelApp
spanish.DeleteDataCheck=&Eliminar también mi configuración y datos de ZettelApp
french.DeleteDataCheck=&Supprimer aussi mes paramètres et données ZettelApp
german.DeleteDataCheck=Auch meine ZettelApp-Einstellungen und -Daten &löschen
italian.DeleteDataCheck=&Elimina anche le mie impostazioni e i miei dati di ZettelApp
dutch.DeleteDataCheck=Ook mijn ZettelApp-instellingen en -gegevens &verwijderen
russian.DeleteDataCheck=Также &удалить мои настройки и данные ZettelApp
japanese.DeleteDataCheck=ZettelApp の設定とデータも削除する(&D)
korean.DeleteDataCheck=ZettelApp 설정과 데이터도 삭제(&D)
arabic.DeleteDataCheck=حذف إعداداتي وبياناتي في ZettelApp أيضًا
DeleteDataNote=Removes settings, saved API keys, logs, automatic backups and ALL your notes (the database and images of your vaults, such as Documents\ZettelApp). This cannot be undone.
brazilianportuguese.DeleteDataNote=Remove configurações, chaves de API salvas, registros, backups automáticos e TODAS as suas notas (o banco de dados e as imagens dos seus cofres, como Documentos\ZettelApp). Isso não pode ser desfeito.
portuguese.DeleteDataNote=Remove definições, chaves de API guardadas, registos, cópias de segurança automáticas e TODAS as suas notas (a base de dados e as imagens dos seus cofres, como Documentos\ZettelApp). Não pode ser anulado.
spanish.DeleteDataNote=Elimina la configuración, las claves de API guardadas, los registros, las copias de seguridad automáticas y TODAS tus notas (la base de datos y las imágenes de tus bóvedas, como Documentos\ZettelApp). No se puede deshacer.
french.DeleteDataNote=Supprime les paramètres, les clés d'API enregistrées, les journaux, les sauvegardes automatiques et TOUTES vos notes (la base de données et les images de vos coffres, comme Documents\ZettelApp). Cette action est irréversible.
german.DeleteDataNote=Entfernt Einstellungen, gespeicherte API-Schlüssel, Protokolle, automatische Sicherungen und ALLE Ihre Notizen (Datenbank und Bilder Ihrer Tresore, z. B. Dokumente\ZettelApp). Das lässt sich nicht rückgängig machen.
italian.DeleteDataNote=Rimuove impostazioni, chiavi API salvate, log, backup automatici e TUTTE le tue note (database e immagini dei tuoi vault, come Documenti\ZettelApp). L'operazione non può essere annullata.
dutch.DeleteDataNote=Verwijdert instellingen, opgeslagen API-sleutels, logboeken, automatische back-ups en AL je notities (de database en afbeeldingen van je kluizen, zoals Documenten\ZettelApp). Dit kan niet ongedaan worden gemaakt.
russian.DeleteDataNote=Удаляет настройки, сохранённые ключи API, журналы, автоматические резервные копии и ВСЕ ваши заметки (базу данных и изображения ваших хранилищ, например Документы\ZettelApp). Это нельзя отменить.
japanese.DeleteDataNote=設定、保存した API キー、ログ、自動バックアップに加えて、すべてのノート (ドキュメント\ZettelApp などの保管庫のデータベースと画像) を削除します。元に戻すことはできません。
korean.DeleteDataNote=설정, 저장된 API 키, 로그, 자동 백업과 함께 모든 노트(문서\ZettelApp 같은 볼트의 데이터베이스와 이미지)를 삭제합니다. 되돌릴 수 없습니다.
arabic.DeleteDataNote=يزيل الإعدادات ومفاتيح API المحفوظة والسجلات والنسخ الاحتياطية التلقائية وجميع ملاحظاتك (قاعدة بيانات مستودعاتك وصورها، مثل المستندات\ZettelApp). لا يمكن التراجع عن ذلك.
DeleteDataContinue=&Continue
brazilianportuguese.DeleteDataContinue=&Continuar
portuguese.DeleteDataContinue=&Continuar
spanish.DeleteDataContinue=&Continuar
french.DeleteDataContinue=&Continuer
german.DeleteDataContinue=&Weiter
italian.DeleteDataContinue=&Continua
dutch.DeleteDataContinue=&Doorgaan
russian.DeleteDataContinue=&Продолжить
japanese.DeleteDataContinue=続行(&C)
korean.DeleteDataContinue=계속(&C)
arabic.DeleteDataContinue=متابعة

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "urlprotocol"; Description: "{cm:RegisterLinks}"; GroupDescription: "{cm:Integration}"
; Unticked: nothing is downloaded unless the user asks. The app does the download (and checks it).
Name: "semanticsearch"; Description: "{cm:SemanticSearch}"; GroupDescription: "{cm:SearchGroup}"; Flags: unchecked

[Files]
Source: "..\dist\ZettelApp\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{autoprograms}\ZettelApp"; Filename: "{app}\ZettelApp.exe"; AppUserModelID: "ZettelApp.Desktop"
Name: "{autodesktop}\ZettelApp"; Filename: "{app}\ZettelApp.exe"; AppUserModelID: "ZettelApp.Desktop"; Tasks: desktopicon

[Registry]
; zettelapp:// links. HKA is HKCU for per-user installs and HKLM for all-users installs.
Root: HKA; Subkey: "Software\Classes\zettelapp"; ValueType: string; ValueName: ""; ValueData: "URL:ZettelApp note link"; Flags: uninsdeletekey; Tasks: urlprotocol
Root: HKA; Subkey: "Software\Classes\zettelapp"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""; Tasks: urlprotocol
Root: HKA; Subkey: "Software\Classes\zettelapp\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\ZettelApp.exe"",0"; Tasks: urlprotocol
Root: HKA; Subkey: "Software\Classes\zettelapp\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZettelApp.exe"" ""%1"""; Tasks: urlprotocol
; The language chosen in this installer, for the app's interface language. Only written when
; there is none yet, so an update doesn't undo a language picked later in Options.
Root: HKCU; Subkey: "Software\ZettelApp\ZettelApp\ui"; ValueType: string; ValueName: "language"; ValueData: "{code:AppLanguage}"; Flags: uninsdeletevalue createvalueifdoesntexist
Root: HKCU; Subkey: "Software\ZettelApp\ZettelApp\search"; ValueType: string; ValueName: "setUpSemantic"; ValueData: "true"; Tasks: semanticsearch

[Run]
Filename: "{app}\ZettelApp.exe"; Description: "{cm:LaunchProgram,ZettelApp}"; Flags: nowait postinstall skipifsilent

[Code]
var
  DeleteUserData: Boolean;

{ The app's interface language: the one picked in this installer. The installer has no
  Chinese, so English on a Chinese Windows was not really a choice: the app then follows
  Windows, which it can show in Chinese. }
function AppLanguage(Param: String): String;
begin
  Result := ActiveLanguage();
  if (Result = 'english') and ((GetUILanguage() and $3FF) = $04) then
    Result := 'system';
end;

{ Asked after the user confirmed the uninstall. Unticked by default; closing the window
  with its X button keeps the data too. }
function AskToDeleteUserData(): Boolean;
var
  Form: TSetupForm;
  Check: TNewCheckBox;
  Note: TNewStaticText;
  ContinueButton: TNewButton;
begin
  Form := CreateCustomForm(ScaleX(460), ScaleY(178), False, True);
  try
    Form.Caption := CustomMessage('DeleteDataTitle');

    Check := TNewCheckBox.Create(Form);
    Check.Parent := Form;
    Check.Left := ScaleX(16);
    Check.Top := ScaleY(16);
    Check.Width := Form.ClientWidth - ScaleX(32);
    Check.Height := ScaleY(17);
    Check.Caption := CustomMessage('DeleteDataCheck');
    Check.Checked := False;

    Note := TNewStaticText.Create(Form);
    Note.Parent := Form;
    Note.AutoSize := False;
    Note.WordWrap := True;
    Note.Left := ScaleX(34);
    Note.Top := Check.Top + Check.Height + ScaleY(6);
    Note.Width := Form.ClientWidth - Note.Left - ScaleX(16);
    Note.Height := ScaleY(80);
    Note.Caption := CustomMessage('DeleteDataNote');

    ContinueButton := TNewButton.Create(Form);
    ContinueButton.Parent := Form;
    ContinueButton.Caption := CustomMessage('DeleteDataContinue');
    ContinueButton.Width := Form.CalculateButtonWidth([ContinueButton.Caption]);
    ContinueButton.Height := ScaleY(23);
    ContinueButton.Left := Form.ClientWidth - ContinueButton.Width - ScaleX(16);
    ContinueButton.Top := Form.ClientHeight - ContinueButton.Height - ScaleY(12);
    ContinueButton.ModalResult := mrOk;
    ContinueButton.Default := True;

    Form.ActiveControl := ContinueButton;
    Form.FlipAndCenterIfNeeded(True, UninstallProgressForm, False);
    Result := (Form.ShowModal() = mrOk) and Check.Checked;
  finally
    Form.Free();
  end;
end;

{ ZettelApp can register zettelapp:// links itself (Options > Windows integration); remove
  that registration when it points at this installation, since the program is gone. }
procedure RemoveOwnLinkHandler();
var
  Command: String;
begin
  if RegQueryStringValue(HKCU, 'Software\Classes\zettelapp\shell\open\command', '', Command) and
     (Pos(Lowercase(ExpandConstant('{app}')), Lowercase(Command)) > 0) then
    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\zettelapp');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  case CurUninstallStep of
    usUninstall:
      begin
        DeleteUserData := (not UninstallSilent()) and AskToDeleteUserData();
        if DeleteUserData then
          { Before the files go: the app also removes its API keys from Credential Manager. }
          Exec(ExpandConstant('{app}\ZettelApp.exe'), '--remove-user-data', '', SW_HIDE,
            ewWaitUntilTerminated, ResultCode);
      end;
    usPostUninstall:
      begin
        RemoveOwnLinkHandler();
        if DeleteUserData then
        begin
          { Whatever the app could not remove itself. Vaults were removed by the app above. }
          DelTree(ExpandConstant('{localappdata}\ZettelApp'), True, True, True);
          RegDeleteKeyIncludingSubkeys(HKCU, 'Software\ZettelApp');
        end;
      end;
  end;
end;
