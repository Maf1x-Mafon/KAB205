"""Deterministic educational simulator. No command execution, filesystem or network access."""
import re
from os_plan import SYSTEMS
CMD='ver systeminfo whoami hostname cd dir mkdir echo type net msiexec winget ipconfig route ping sc.exe powershell exit help cls'
PS='Install-WindowsFeature Get-WindowsFeature Install-ADDSForest Get-ADDomain New-ADUser Set-ADAccountPassword Enable-ADAccount Get-ADUser Get-ComputerInfo Get-Location Get-ChildItem New-Item Set-Location Set-Content Get-Content Get-LocalUser Get-LocalGroupMember Get-WindowsCapability Add-WindowsCapability Get-NetAdapter New-NetIPAddress Get-NetIPConfiguration Get-Service Start-Service Set-Service Test-NetConnection cmd Get-Help '+CMD
BASH='whoami pwd ls mkdir cd touch cat useradd id apt dpkg snap ip systemctl ss help clear'
cap='OpenSSH.Server~~~~0.0.1.0'
goals=[
 'edition user ps pwd back','', 'folder cd file dir read','', 'add inspect group','', 'msi list before install after','', 'adapter addr config ping','', 'status auto start running port']
unix=['identity pwd folder cd file dir','add inspect homes','update htop deb snap verify','adapter up addr gateway routes','install auto start running port']
def run(row,history):
 sys,k,folder,user,ip=(row[x] for x in ('sys','k','folder','user','ip'))
 lin=sys==2
 required=[] if not row['task'] else 'role forest domain created password enabled verified'.split() if k==12 else (unix[k//2-1] if lin else goals[k]).split()
 if sys==1 and k==6:required.insert(1,'zip')
 scenario=row.get('commands',[])
 if scenario:required=list(range(len(scenario)))
 got=set()
 stack=['bash' if lin else 'cmd']
 parents=[]
 home='/root' if lin else r'C:\Users\Administrator'
 host=['SRV25','WS11','ubuntu'][sys]
 path=home
 sep='/' if lin else '\\'
 target=home+sep+folder
 file='report.txt' if lin else 'check.txt'
 log=[]
 def prompt():
  if lin:return 'root@ubuntu:'+path.replace('/root','~')+'#'
  return ('PS ' if stack[-1]=='ps' else '')+path+'>'
 def names():
  if lin:return (BASH+' adduser apt-get hostname').split()
  if stack[-1]=='cmd':return (CMD+' md').split()
  if scenario:return list(dict.fromkeys([c.split()[0] for c,_ in scenario]+['help','exit','cls']))
  return (PS if k==12 else PS[PS.index('Get-ComputerInfo'):]).split()
 def mark(key,msg='OK'):
  got.add(key)
  return msg
 def evaluate(raw):
  nonlocal path
  ps=stack[-1]=='ps'
  if raw.count('"')%2 or raw.count("'")%2:return 'Закройте кавычки и повторите команду.'
  cmd=' '.join(raw.replace('"','').replace("'","").split())
  if not cmd:return ''
  if not lin:
   cmd=cmd.lower()
   cmd=re.sub(r'^(powershell|cmd|msiexec|net|ipconfig|ping|winget)\.exe(?= |$)',r'\1',cmd)
   if not ps and cmd.startswith('sc '):cmd='sc.exe '+cmd[3:]
  if cmd in ('clear','cls','clear-host'):return ''
  if cmd in ('help','get-help','?','--help'):return '   '.join(names())
  if cmd.startswith(('help ','get-help ')) or cmd.endswith((' --help',' /?')):
   name=cmd.split()[1 if cmd.startswith(('help ','get-help ')) else 0]
   return {'cd':'cd <path>','mkdir':'mkdir <directory>','net':'net user [name] [* /add] · net localgroup <group>','ip':'ip addr | link | route','apt':'apt update | install <package>','systemctl':'systemctl status | start | enable <service>','sc.exe':'sc.exe query | start | config <service>','new-netipaddress':'-InterfaceAlias <name> -IPAddress <ip> -PrefixLength <n> -DefaultGateway <ip>','set-service':'-Name <service> -StartupType <type>','add-windowscapability':'-Online -Name <component>','echo':'echo <text> > <file>'}.get(name,'Команды этой оболочки\n'+'   '.join(names()))
  if not lin and cmd in ('powershell','powershell -nologo','cmd'):
   if len(stack)>5:return 'Завершите вложенную оболочку через exit.'
   parents.append(path)
   stack.append('cmd' if cmd=='cmd' else 'ps')
   return mark('ps','Windows PowerShell 5.1') if stack[-1]=='ps' else 'Microsoft Windows'
  if cmd=='exit':
   if len(stack)==1:return 'Основная консоль лаборатории.'
   stack.pop()
   path=parents.pop()
   return mark('back','CMD') if len(stack)==1 and 'pwd' in got else stack[-1]
  if scenario and ps:
   def signature(s):
    parts=s.lower().split()
    if len(parts)>1 and parts[1]=='-name' and parts[0] in ('get-service','start-service','get-windowsfeature','install-windowsfeature','resolve-dnsname'):parts.pop(1)
    if len(parts)>1 and parts[1]=='-uri' and parts[0]=='invoke-webrequest':parts.pop(1)
    if len(parts)>2 and len(parts)%2==1 and all(x.startswith('-') for x in parts[1::2]):
     return parts[0],sorted(zip(parts[1::2],parts[2::2]))
    return parts
   step=len(got.intersection(required))
   if step<len(scenario) and signature(cmd)==signature(scenario[step][0]):
    return mark(step,scenario[step][1])
   for previous,output in reversed(scenario[:step]):
    if signature(previous)==signature(cmd):return output
   if cmd.split()[0] in [c.split()[0].lower() for c,_ in scenario]:
    return 'Проверьте параметры и порядок действий. Откройте подсказку к текущему шагу.'
  if cmd=='whoami' and 'forest' in got:return row['domain'].split('.')[0]+'\\administrator'
  if cmd=='whoami':return mark('identity' if lin else 'user','root' if lin else host.lower()+'\\administrator')
  if cmd=='hostname':return host
  if (lin and cmd=='pwd') or (ps and cmd in ('pwd','get-location','gl')):return mark('pwd',path)
  if not lin and not ps and cmd in ('cd','echo %cd%'):return path
  if ps:
   cmd=re.sub(r'^(?:set-location|sl|cd) (?:-path |-literalpath )?', 'cd ',cmd)
   cmd=re.sub(r'^new-item (?:-path )?(\S+) -itemtype directory$',r'mkdir \1',cmd)
   cmd=re.sub(r'^new-item -itemtype directory (?:-path )?(\S+)$',r'mkdir \1',cmd)
  if not lin:
   if cmd=='cd..' and not ps:cmd='cd ..'
   cmd=re.sub(r'^(?:chdir|cd) (?:/d )?', 'cd ',cmd)
   cmd=re.sub(r'^md ', 'mkdir ',cmd)
  if cmd in ('cd','cd ~') and (lin or ps):path=home;return path
  if cmd=='cd ..':
   if path==home:return 'Вы в стартовой директории лаборатории.'
   path=home
   return path
  if cmd.startswith(('mkdir ','cd ')):
   action,arg=cmd.split(' ',1)
   if not lin:arg=arg.replace('/','\\')
   arg=arg.rstrip(sep).removeprefix('.'+sep)
   if lin and arg.startswith('~/'):arg=home+arg[1:]
   if action=='cd' and arg==(home if lin else home.lower()):path=home;return path
   if arg==(target if lin else target.lower()) or path==home and arg==(folder if lin else folder.lower()):
    cmd=action+' '+folder.lower()
   else:return 'Проверьте имя каталога и текущую папку.'
  if cmd=='mkdir '+folder.lower():
   if path!=home or 'folder' in got:return 'Проверьте путь. Каталог уже существует или вы не в стартовой папке.'
   return mark('folder',target)
  if cmd=='cd '+folder.lower():
   if 'folder' not in got:return 'Каталог не найден'
   path=target
   return mark('cd',target)
  if cmd in (('ls','ls -l','ls -la','ls -al','ls .','ls -a') if lin else ('dir','dir /b','dir .')) or ps and cmd in ('ls','get-childitem','get-childitem .','gci'):
   if path==home:return folder if 'folder' in got else 'tools.msi' if not lin else '.profile'
   return mark('dir',file) if 'file' in got else 'Пусто'
  if lin:
   if cmd=='ls /':return 'bin etc home root tmp usr var'
   if cmd=='cat /etc/os-release':return 'PRETTY_NAME="Ubuntu 26.04 LTS"'
   if cmd in ('touch report.txt','touch ./report.txt','touch '+target+'/report.txt') and path==target:return mark('file','')
   if cmd in ('useradd -m analyst','useradd --create-home analyst','adduser analyst'):return mark('add','')
   if cmd=='id analyst' and 'add' in got:return mark('inspect','uid=1001(analyst) gid=1001(analyst)')
   if re.fullmatch(r'ls(?: -(?:a|l|al|la))? /home/?',cmd):return mark('homes','analyst') if 'add' in got else ''
   if cmd in ('apt update','apt-get update'):return mark('update','Reading package lists... Done')
   pkg=re.fullmatch(r'apt(?:-get)?(?: -y)? install(?: -y)? (htop|openssh-server|/tmp/demo\.deb)(?: -y)?',cmd)
   if pkg and pkg[1]=='htop':
    if 'update' not in got:return 'Сначала обновите индекс пакетов APT.'
    return mark('htop','Setting up htop')
   if pkg and pkg[1]=='/tmp/demo.deb':return mark('deb','Setting up demo')
   if cmd=='dpkg -i /tmp/demo.deb':return mark('deb','Setting up demo')
   if cmd=='snap install hello-world':return mark('snap','hello-world installed')
   if cmd=='dpkg -s htop' and 'htop' in got:return mark('verify','Status: install ok installed')
   cmd=re.sub(r'^ip (?:a|address)(?= |$)','ip addr',cmd)
   cmd=re.sub(r'^ip r(?= |$)','ip route',cmd)
   if re.fullmatch(r'ip (?:addr|link)(?: show)?(?: (?:dev )?enp0s3)?',cmd):return mark('adapter','enp0s3 '+('UP' if 'up' in got else 'DOWN')+(' inet '+ip+'/24' if 'addr' in got else ''))
   if cmd in ('ip link set enp0s3 up','ip link set dev enp0s3 up'):return mark('up','')
   if cmd.replace('ip address','ip addr')=='ip addr add '+ip+'/24 dev enp0s3':return mark('addr','')
   if cmd in ('ip route add default via 192.0.2.1','ip route add default via 192.0.2.1 dev enp0s3') and {'up','addr'}<=got:return mark('gateway','')
   if cmd in ('ip route','ip r','ip route show'):return mark('routes','default via 192.0.2.1 dev enp0s3') if 'gateway' in got else 'Нет маршрута по умолчанию'
   if pkg and pkg[1]=='openssh-server':return mark('install','Setting up openssh-server')
   if 'install' in got:
    if cmd.startswith('systemctl '):cmd=cmd.removesuffix('.service')
    if cmd=='systemctl enable ssh':return mark('auto','enabled')
    if cmd in ('systemctl enable --now ssh','systemctl --now enable ssh','systemctl enable ssh --now'):got.add('auto');return mark('start','active')
    if cmd=='systemctl start ssh':return mark('start','')
    if cmd=='systemctl status ssh':return mark('running','active (running)') if 'start' in got else 'inactive'
    if re.fullmatch(r'ss(?: -[ltnp]+)+',cmd) and set('ltn')<=set(cmd) and 'start' in got:return mark('port','LISTEN 0 128 0.0.0.0:22')
  else:
   if k==12 and ps:
    domain=row['domain']
    dn='DC='+domain.replace('.',',DC=')
    if cmd in ('install-windowsfeature ad-domain-services -includemanagementtools','install-windowsfeature -name ad-domain-services -includemanagementtools','install-windowsfeature -includemanagementtools -name ad-domain-services'):
     return mark('role','Success True · AD-Domain-Services · RSAT-AD-Tools')
    if cmd in ('get-windowsfeature ad-domain-services','get-windowsfeature -name ad-domain-services'):return 'Installed' if 'role' in got else 'Available'
    if cmd in ('install-addsforest -domainname '+domain+' -installdns','install-addsforest -installdns -domainname '+domain):
     if 'role' not in got:return 'Сначала установите роль AD DS.'
     if 'forest' in got:return 'Лес уже создан.'
     return mark('forest','DSRM ••••••••\nDNS installed · Перезагрузка…\n'+domain.split('.')[0]+'\\Administrator')
    if 'forest' in got:
     if cmd=='get-addomain':return mark('domain','DNSRoot : '+domain+'\nDistinguishedName : '+dn)
     if cmd in ('new-aduser -name '+user+' -samaccountname '+user,'new-aduser -samaccountname '+user+' -name '+user):
      if 'created' in got:return 'Пользователь уже существует.'
      return mark('created','CN='+user+',CN=Users,'+dn)
     if 'created' in got:
      cmd=re.sub(r'^(set-adaccountpassword|enable-adaccount|get-aduser) -identity ',r'\1 ',cmd)
      if cmd in ('set-adaccountpassword '+user+' -reset','set-adaccountpassword -reset -identity '+user):return mark('password','Пароль учебной записи установлен.')
      if cmd=='enable-adaccount '+user:
       if 'password' not in got:return 'Сначала задайте пароль.'
       return mark('enabled','')
      if cmd=='get-aduser '+user:
       value='DistinguishedName : CN='+user+',CN=Users,'+dn+'\nEnabled : '+str('enabled' in got)
       return mark('verified',value) if 'enabled' in got else value


   if cmd=='ver':return 'Microsoft Windows [Version 10.0]'
   if cmd=='systeminfo' or ps and cmd=='get-computerinfo':return mark('edition','OS Name: '+SYSTEMS[sys]+'\nHost Name: '+host)
   if ps:
    cmd=cmd.replace(r'.\check.txt','check.txt')
    if cmd in ('new-item -itemtype file -path check.txt -value ok','new-item -path check.txt -itemtype file -value ok','new-item check.txt -itemtype file -value ok','new-item check.txt -value ok','set-content -value ok -path check.txt'):cmd='set-content check.txt ok'
    if cmd in ('new-item -itemtype file -path check.txt','new-item -path check.txt -itemtype file','new-item check.txt -itemtype file','new-item check.txt') and path==target:
     return 'Для задания нужно записать в файл строку OK. Используйте Set-Content.'
    if cmd=='get-content -path check.txt':cmd='get-content check.txt'
   elif cmd in (r'echo ok > .\check.txt',r'type .\check.txt'):cmd=cmd.replace(r'.\check.txt','check.txt')
   if re.fullmatch(r'echo ok\s*>\s*check\.txt',cmd) or ps and cmd in ('set-content check.txt ok','set-content -path check.txt -value ok'):
    if path==target:return mark('file','OK')
    return 'Проверьте рабочую папку'
   if cmd=='type check.txt' or ps and cmd in ('get-content check.txt','cat check.txt'):
    return mark('read','OK') if 'file' in got and path==target else 'Файл не найден'
   if cmd in ('net user '+user+' * /add','net user '+user+' /add *'):
    if 'add' in got:return 'Пользователь уже существует.'
    return mark('add','Учебный пароль назначен автоматически. Участник Users.')
   if cmd=='net user' or ps and cmd=='get-localuser':return 'Administrator Guest '+(user if 'add' in got else '')
   if 'add' in got:
    if cmd=='net user '+user or ps and cmd in ('get-localuser '+user,'get-localuser -name '+user):return mark('inspect',user+'   Enabled   Users')
    if cmd=='net localgroup users' or ps and cmd in ('get-localgroupmember users','get-localgroupmember -group users'):return mark('group',host+'\\'+user)
    if cmd=='net localgroup users '+user+' /add':return 'Уже в группе Users'
   if cmd in ('msiexec /i tools.msi','msiexec.exe /i tools.msi',r'msiexec /i .\tools.msi'):return mark('msi','Tools installed')
   if re.fullmatch(r'winget install(?: --id)? 7zip\.7zip(?: -e| --exact)?',cmd):return mark('zip','7-Zip installed')
   if cmd=='winget list':
    result=('Tools 1.0\n' if 'msi' in got else '')+('7zip.7zip' if 'zip' in got else '')
    return mark('list',result) if 'msi' in got and (sys==0 or 'zip' in got) else result or 'Нет пакетов'
   if ps:
    if cmd=='get-windowscapability -online' or any(cmd in ('get-windowscapability -online -name '+name, 'get-windowscapability -name '+name+' -online') for name in [cap.lower(),'openssh*','openssh.server*']):
     ready='install' in got or k==10
     return mark('after' if ready else 'before',cap+'   '+('Installed' if ready else 'NotPresent'))
    if cmd in ('add-windowscapability -online -name '+cap.lower(),'add-windowscapability -name '+cap.lower()+' -online'):
     if k==6 and 'before' not in got:return 'Сначала проверьте исходное состояние компонента через Get-WindowsCapability.'
     return mark('install','Online: True   RestartNeeded: False')
    if cmd=='get-netadapter':return mark('adapter','Ethernet   3   Up')
    if cmd.startswith('new-netipaddress '):
     if k==8 and 'adapter' not in got:return 'Сначала проверьте имя или индекс адаптера через Get-NetAdapter.'
     tokens=cmd.split()[1:]
     if len(tokens)==8 and dict(zip(tokens[::2],tokens[1::2])) in [dict(zip((key,'-ipaddress','-prefixlength','-defaultgateway'),(val,ip,'24','192.0.2.1'))) for key,val in [('-interfacealias','ethernet'),('-interfaceindex','3')]]:return mark('addr',ip+'/24')
     return 'Сверьте адаптер, адрес, длину префикса и шлюз с заданием.'
   if cmd in ('ipconfig','ipconfig /all') or ps and cmd=='get-netipconfiguration':
    return mark('config','Ethernet   '+ip+'/24   Gateway 192.0.2.1') if 'addr' in got else mark('adapter','Ethernet   No IPv4')
   if cmd=='route print':return '0.0.0.0   192.0.2.1' if 'addr' in got else 'Loopback'
   if cmd in ('ping 192.0.2.1','ping -n 1 192.0.2.1','ping 192.0.2.1 -n 1') or ps and cmd in ('test-netconnection 192.0.2.1','test-netconnection -computername 192.0.2.1'):return mark('ping','Reply from 192.0.2.1   time<1ms') if 'addr' in got else 'Destination unreachable'
   if k==10 or 'install' in got:
    if ps:cmd=re.sub(r'^(get-service|set-service|start-service) -name sshd(?= |$)',r'\1 sshd',cmd)
    if cmd=='sc.exe query sshd' or ps and cmd=='get-service sshd':
     active='start' in got
     return mark('running' if active else 'status','sshd   '+('Running' if active else 'Stopped')+('   Automatic' if 'auto' in got else '   Manual'))
    if cmd in ('sc.exe config sshd start= auto','sc.exe config sshd start=auto') or ps and cmd in ('set-service sshd -startuptype automatic','set-service -startuptype automatic -name sshd'):return mark('auto','Automatic')
    if cmd in ('sc.exe start sshd','net start sshd') or ps and cmd=='start-service sshd':
     if k==10 and 'status' not in got:return 'Сначала проверьте исходное состояние службы sshd.'
     return mark('start','Running')
    if ps and re.fullmatch(r'(?:test-netconnection|tnc) (?:(?:-computername )?(?:localhost|127\.0\.0\.1) -port 22|-port 22 -computername (?:localhost|127\.0\.0\.1))',cmd):return mark('port','TcpTestSucceeded = True') if 'start' in got else 'TcpTestSucceeded = False'
   if not ps and '-' in cmd.split()[0]:return 'Этот командлет требует PowerShell.'
  return 'Команда или параметры недоступны в данном состоянии учебной среды. Справка — help.'
 for raw in history:
  pre=prompt()
  result=evaluate(raw)
  if raw.strip().lower() in ('clear','cls','clear-host'):log=[]
  else:log.append([pre,raw,result])
 return dict(log=log,prompt=prompt(),commands=names(),steps=[x in got for x in required],shell=stack[-1])

