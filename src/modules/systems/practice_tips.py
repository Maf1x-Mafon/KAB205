"""In-memory practice hints, independent from lesson evidence and grading."""
import json

# Same order as linux_checks.STEPS. The first exercise also accepts other orders.
LINUX = [
    [
        'Сначала войдите в тренажёр. Команда «whoami» показывает имя пользователя, а «cat» читает файл. Название дистрибутива хранится в /etc/os-release.',
        'Команда «pwd» выводит полный путь к рабочему каталогу. Запомните, откуда начинается ваш путь.',
        'После «ls» через пробел укажите путь. Один знак / означает корень файловой системы.',
    ],
    [
        'Для создания папки используйте «mkdir» и имя из задания. Укажите только имя, чтобы создать её в текущем каталоге.',
        'Вы всё ещё в родительской папке. После «cd» укажите имя созданного каталога. Проверьте, как изменилось приглашение.',
        'Пустой файл можно создать с помощью «touch». После пробела укажите имя вместе с расширением .txt.',
        'Чтобы посмотреть содержимое текущей папки, запустите «ls» без пути. Сверьте имя файла и его расширение.',
    ],
    [
        'Добавьте ключ «-m» между «useradd» и логином. Так домашний каталог появится вместе с учётной записью.',
        'После «id» укажите логин нового пользователя. Без логина увидите информацию о том, под кем вошли сами.',
        'Домашние папки обычных пользователей находятся в /home. Посмотрите содержимое этого каталога с помощью «ls».',
    ],
    [
        'У менеджера «apt» действие «update» обновляет сведения о доступных пакетах. На этом шаге имя пакета не требуется.',
        'Для пакета из репозитория используйте «apt install». Через пробел укажите название программы из задания.',
        'Локальный файл .deb уже лежит в /tmp. После «dpkg» укажите ключ установки «-i» и полный путь к файлу.',
        'Теперь смените менеджер пакетов. После «snap» укажите действие «install» и имя пакета с дефисом.',
    ],
    [
        'У команды «ip» раздел «addr» можно сократить до «a». В выводе найдите имя сетевого интерфейса и его состояние.',
        'Начните с «ip link set». Затем укажите имя интерфейса из задания и состояние «up».',
        'После «ip addr add» введите адрес и длину префикса через / без пробелов. Затем напишите «dev» и имя интерфейса.',
        'Для маршрута по умолчанию за «ip route add» идут «default via» и адрес шлюза. Длину префикса здесь не пишут.',
        'Откройте раздел «route» команды «ip» без действия «add». Найдите строку шлюза и строку локальной сети.',
    ],
    [
        'Серверная часть SSH устанавливается из репозитория через «apt install». Нужен пакет openssh-server.',
        'В «echo» заключите директиву PermitRootLogin и запрещающее значение no в общие одинарные кавычки. После > укажите путь /etc/ssh/sshd_config.d/10-lab.conf.',
        'Для запуска при загрузке системы используйте «systemctl» с действием «enable». Имя службы в Ubuntu — ssh.',
        'Автозапуск уже настроен. Чтобы служба заработала сейчас, смените действие «systemctl» на «start» и сохраните имя службы.',
        'Запросите «status» той же службы через «systemctl». Проверьте строку Active.',
        'Для проверки итоговой конфигурации сервера используйте «sshd» с ключом «-T». Здесь важна заглавная буква.',
    ],
]

# The keys identify the actual exercise, not the position in the menu.
WINDOWS = {
    0: [
        'В CMD команда «ver» показывает только версию. Запросите «systeminfo» и найдите строку OS Name.',
        'Узнайте, под какой учётной записью работаете. Команда «whoami» выводит имя компьютера и логин.',
        'Из CMD запустите «powershell». Убедитесь, что перед путём появилось PS.',
        '@psУзнать текущую папку в PowerShell помогает «Get-Location». Обратите внимание на букву диска.',
        'Завершите вложенную оболочку через «exit». В приглашении снова должен остаться путь без PS.',
    ],
    2: [
        'После «mkdir» укажите имя каталога из задания. Проверьте, в какой папке вы его создаёте.',
        'Перейдите в созданный каталог через «cd» и его имя. Путь в приглашении должен измениться.',
        'Сначала «echo» и текст из задания, затем знак > и имя файла с расширением .txt. Знак > направляет вывод в файл.',
        'Посмотрите список файлов текущей папки через «dir». Проверьте, появился ли нужный файл.',
        'Для чтения содержимого в CMD используйте «type» и имя файла с расширением. Сравните вывод с исходным текстом.',
    ],
    4: [
        'После «net user» укажите логин, затем отдельную звёздочку и параметр «/add». Звёздочка заменяет пароль в командной строке. Личный пароль не вводите.',
        'Повторите «net user» с одним логином. Уберите звёздочку и «/add», чтобы посмотреть свойства записи.',
        'Узнайте состав локальной группы через «net localgroup» и имя группы Users. Проверьте, есть ли в списке ваш логин.',
    ],
    6: [
        'Для файла MSI используйте «msiexec» с ключом установки «/i». Имя файла берите вместе с расширением.',
        'Посмотрите перечень установленных программ. Для этого у «winget» есть действие «list».',
        '@psПосмотрите состояние компонента через «Get-WindowsCapability» с параметром «-Online». Сохраните полное имя вместе с тильдами и версией.',
        '@psВ «Add-WindowsCapability» укажите «-Online», затем «-Name» и полное имя компонента из предыдущей строки. Слово NotPresent в имя не входит.',
        '@psСнова запросите список через «Get-WindowsCapability» с параметром «-Online». Сравните состояние компонента до и после установки.',
    ],
    8: [
        '@psС помощью «Get-NetAdapter» найдите имя адаптера со статусом Up. Сохраните его для следующего шага.',
        '@psВ «New-NetIPAddress» задайте адаптер через -InterfaceAlias, адрес через -IPAddress, длину префикса числом через -PrefixLength и шлюз через -DefaultGateway.',
        '@psЗапросите «Get-NetIPConfiguration» и отдельно сверьте адрес машины, длину префикса и адрес шлюза.',
        'Проверьте доступность шлюза с помощью «ping». После команды нужен адрес шлюза без длины префикса.',
    ],
    10: [
        '@psЗапросите исходное состояние через «Get-Service» и имя службы sshd. Сделайте это до её запуска.',
        '@psПосле «Set-Service» укажите имя службы, затем параметр «-StartupType» со значением Automatic.',
        '@psДля немедленного запуска используйте «Start-Service» с тем же именем службы. Тип запуска менять повторно не нужно.',
        '@psПовторите запрос «Get-Service» с именем службы и сравните её состояние с исходным.',
        '@psПроверьте эту же машину через «Test-NetConnection». Укажите localhost, затем параметр «-Port» и номер порта SSH из задания.',
    ],
    12: [
        '@psПосле «Install-WindowsFeature» укажите роль AD-Domain-Services. Ключ «-IncludeManagementTools» добавит средства управления.',
        '@psДля нового леса используйте «Install-ADDSForest». После «-DomainName» укажите домен из задания и добавьте ключ «-InstallDNS».',
        '@psПосле учебной перезагрузки запросите «Get-ADDomain». Сверьте имя созданного домена с условием.',
        '@psУ «New-ADUser» параметр «-Name» задаёт имя, а «-SamAccountName» — логин. В этой практике они совпадают.',
        '@psВ «Set-ADAccountPassword» укажите логин после «-Identity» и добавьте «-Reset». Пароль тренажёр задаст сам.',
        '@psНовую запись нужно включить через «Enable-ADAccount». После «-Identity» укажите её логин.',
        '@psНайдите пользователя через «Get-ADUser» с параметром «-Identity» и логином. Проверьте состояние записи и домен в DistinguishedName.',
    ],
}
ZIP = 'В «winget install» укажите идентификатор пакета 7zip.7zip. Точка входит в идентификатор.'

# Only conceptual cues are included in the exam document.
EXAM = {
    (2, 2): 'Перед созданием файла проверьте своё местоположение. После создания сравните список файлов с условием.',
    (2, 4): 'Для проверки записи и её домашней папки нужны два отдельных наблюдения. Убедитесь, что проверяете нужного пользователя.',
    (2, 6): 'Определите источник каждого пакета. Для последнего пункта нужна отдельная проверка уже установленной программы.',
    (2, 8): 'Разделите задачу на состояние интерфейса, его адрес и маршрут. Сверьте адрес устройства с адресом шлюза.',
    (2, 10): 'Установка, запуск и доступность по сети проверяются по-разному. Сопоставьте каждую проверку с её выводом.',
    (1, 0): 'Следите за приглашением командной строки. По нему видно, в какой оболочке вы сейчас работаете.',
    (1, 2): 'Сначала проверьте текущую папку. Отдельно убедитесь, что файл появился и в нём сохранился нужный текст.',
    (1, 4): 'Проверьте свойства учётной записи и состав нужной группы по отдельности. Не вводите личный пароль.',
    (1, 8): 'Сверьте имя адаптера с выводом системы. После настройки проверьте, с каким узлом требуется установить связь.',
    (1, 10): 'Запишите начальное состояние службы. В конце сверьте результат запуска и доступность порта.',
    (0, 12): 'Разделите задание на подготовку сервера, создание домена и работу с учётной записью. Проверьте каждый этап отдельно.',
    (0, 4): 'Уточните, какую запись требует задание. Для проверки членства найдите её в списке участников группы.',
    (0, 6): 'Проверьте, где искать установленную программу и где искать системный компонент. Сравните состояние компонента до и после установки.',
    (0, 8): 'Различайте параметры сетевого адаптера и адрес соседнего узла. Проверьте и настройки, и связь.',
    (0, 10): 'Текущее состояние, поведение после перезагрузки и доступность порта — три разные проверки.',
}


MARKUP = """
<style>
:is(#labtask,#lab-goals) #practice-tips {
  --lamp:#975409;max-width:100%;min-width:0;box-sizing:border-box;
  border:1px solid #db9a344f;border-radius:14px;background:#e7a32910;
  padding:0;margin:14px 0;color:inherit;overflow-wrap:anywhere;
}
[data-theme=dark] :is(#labtask,#lab-goals) #practice-tips{--lamp:#ffbf55}
:is(#labtask,#lab-goals) #practice-tips[hidden]{display:none!important}
:is(#labtask,#lab-goals) #practice-tips>summary{
  display:flex;align-items:center;list-style:none;cursor:pointer;min-height:46px;
  box-sizing:border-box;padding:11px 14px;margin:0;border-radius:13px;gap:10px;
  font:650 15px/1.4 system-ui;color:inherit;letter-spacing:normal;text-transform:none
}
#practice-tips>summary::-webkit-details-marker{display:none}
#practice-tips>summary:focus-visible{outline:2px solid var(--lamp);outline-offset:3px}
#practice-tips>summary:hover{background:#e7a32912}
#practice-tips>summary svg{flex:none;color:var(--lamp)}
#practice-tips>summary:after{
  content:'';display:block;margin:0 3px 3px auto;flex:none;width:7px;height:7px;
  border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg)
}
#practice-tips[open]>summary:after{transform:rotate(225deg);margin-bottom:-4px}
:is(#labtask,#lab-goals) #practice-tips #practice-clue{
  font:400 15px/1.6 system-ui;margin:0;padding:1px 14px 15px;
  color:inherit;overflow-wrap:anywhere;white-space:normal
}
</style>
<details id="practice-tips" hidden>
<summary><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.9" aria-hidden="true"><path d="M9 17c0-3-4-3.5-4-8a7 7 0 0 1 14 0c0 4.5-4 5-4 8Zm0 3h6m-4 2.5h2M8 9a4 4 0 0 1 4-4"/></svg><span id="practice-caption">Подсказка</span></summary>
<div id="practice-clue" aria-live="polite" aria-atomic="true"></div>
</details>
"""

SCRIPT = """
function updatePracticeTips(lesson,step,shell){
 const box=document.getElementById('practice-tips');
 const lines=__PRACTICE_TIPS__[lesson];
 if(box.dataset.lesson!==String(lesson)){
   box.open=false;
   box.dataset.lesson=String(lesson);
 }
 const general=typeof lines==='string';
 const hint=general?lines:lines?.[step];
 box.hidden=!hint;
 if(!hint){box.open=false;return}
 const caption=general?'Подсказка':'Подсказка · шаг '+(step+1)+' из '+lines.length;
 const text=hint.replace(/^@ps/,shell==='ps'?'':'В CMD введите «powershell». ');
 const label=document.getElementById('practice-caption'), content=document.getElementById('practice-clue');
 if(label.textContent!==caption)label.textContent=caption;
 if(content.textContent!==text)content.textContent=text;
}
"""


def lesson_hints(row, exam):
    if not row['task']:
        return []
    system, k = row['sys'], row['k']
    if exam:
        return EXAM.get((system, k), '')
    if row.get('commands'):
        return ['@psВведите «'+command+'».' for command,_ in row['commands']]
    hints = WINDOWS.get(k, [])[:]
    if k == 6 and system == 1:
        hints.insert(1, ZIP)
    return hints


def _attach(source, rows, anchor, hook, call):
    if anchor not in source or hook not in source or 'id="practice-tips"' in source:
        return source
    data = json.dumps(rows, ensure_ascii=False).replace('<', r'\u003c')
    script = SCRIPT.replace('__PRACTICE_TIPS__', data)
    source = source.replace(anchor, anchor + MARKUP, 1)
    return source.replace(hook, script + hook + '\n ' + call + ';\n', 1)


def linux(source):
    return _attach(source, LINUX,
        '<div id="lab-goals" aria-label="Шаги практики">',
        'function renderGoals(){',
        'updatePracticeTips(index,index===0?goals[0].findIndex((_,i)=>!firstDone.has(i)):passed)')


def windows(source, rows, exam):
    return _attach(source, [lesson_hints(r, exam) for r in rows],
        '<p id="task"></p>', 'function render(a){',
        'updatePracticeTips(a.i,a.sim.steps.findIndex(ok=>!ok),a.sim.shell)')
