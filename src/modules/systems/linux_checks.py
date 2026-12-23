"""Only validate exercise evidence. These strings are never sent to an OS."""
STEPS=(
    ('whoami','pwd','ls /'),
    ('mkdir lab','cd lab','touch notes.txt','ls'),
    ('useradd -m student','id student','ls /home'),
    ('apt update','apt install htop','dpkg -i /tmp/demo.deb','snap install hello-world'),
    ('ip a','ip link set enp0s3 up','ip addr add 192.0.2.10/24 dev enp0s3','ip route add default via 192.0.2.1','ip route'),
    ( 'apt install openssh-server',"echo 'PermitRootLogin no' > /etc/ssh/sshd_config.d/10-lab.conf",'systemctl enable ssh' ,'systemctl start ssh','systemctl status ssh','sshd -T'),
)
ALIASES={
    "ls /root/lab": "ls",
    "ls /root/lab/": "ls",
    "ls .": "ls",
    "ls ./": "ls",
    "ls /home/": "ls /home",
    "cd lab/": "cd lab",
    "cd ./lab": "cd lab",
    "cd /root/lab": "cd lab",
    "cd /root/lab/": "cd lab",
    "mkdir ./lab": "mkdir lab",
    "mkdir lab/": "mkdir lab",
    "mkdir /root/lab": "mkdir lab",
    "mkdir -p lab": "mkdir lab",
    "touch ./notes.txt": "touch notes.txt",
    "touch /root/lab/notes.txt": "touch notes.txt",
    "useradd student -m": "useradd -m student",
    "useradd --create-home student": "useradd -m student",
    "apt-get update": "apt update",
    "apt-get install htop": "apt install htop",
    "apt-get install openssh-server": "apt install openssh-server",
    "dpkg --install /tmp/demo.deb": "dpkg -i /tmp/demo.deb",
    "ip addr": "ip a",
    "ip address": "ip a",
    "ip addr show": "ip a",
    "ip address show": "ip a",
    "ip link set dev enp0s3 up": "ip link set enp0s3 up",
    "ip address add 192.0.2.10/24 dev enp0s3": "ip addr add 192.0.2.10/24 dev enp0s3",
    "ip route add default via 192.0.2.1 dev enp0s3": "ip route add default via 192.0.2.1",
    "ip route show": "ip route",
    "ip r": "ip route",
    "systemctl enable ssh.service": "systemctl enable ssh",
    "systemctl start ssh.service": "systemctl start ssh",
    "systemctl status ssh.service": "systemctl status ssh",
    "echo \"PermitRootLogin no\" > /etc/ssh/sshd_config.d/10-lab.conf": "echo 'PermitRootLogin no' > /etc/ssh/sshd_config.d/10-lab.conf",
    "echo PermitRootLogin no > /etc/ssh/sshd_config.d/10-lab.conf": "echo 'PermitRootLogin no' > /etc/ssh/sshd_config.d/10-lab.conf"
}

INTRO_ALIASES={'cat /etc/os-release': 'whoami', 'id': 'whoami', 'id root': 'whoami', 'ls /tmp': 'ls /', 'ls /tmp/': 'ls /', 'ls //': 'ls /'}
TOTAL=len(STEPS)*2-1

def valid(d,prev,count,grants=None,saved=None):
    import re
    flags=d.get('solved',[])
    if not isinstance(flags,list) or len(flags)>40:return False
    from lesson_grants import available
    policy=grants or {'through':-1,'lessons':{}}
    old=saved or {}
    for key in flags:
        if not isinstance(key,str) or not re.fullmatch(r'(?:[0-9]|10):(?:[0-9]|result)',key):return False
        index=int(key.split(':')[0])
        if index>count and not available(policy,index) and key not in old.get('solved',[]):return False
    if not 0<=prev<TOTAL or count not in (prev,prev+1):return False
    records=d.get('terminal')
    if not isinstance(records,list) or len(records)!=len(STEPS):return False
    for i,commands in enumerate(records):
        if not isinstance(commands,list) or len(commands)>100:return False
        if commands and i*2>prev and not available(policy,i*2):
            logs=old.get('terminal',[])
            if i>=len(logs) or logs[i]!=commands:return False
        for line in commands:
            if not isinstance(line,str) or len(line)>160 or not line.isprintable():return False
    if count==prev+1:
        # Odd positions in the outline are readings, with no terminal of their own.
        if prev%2:return d.get('layoutVersion')==2
        practice=prev//2
        stream=(ALIASES.get(cmd,cmd) for cmd in records[practice])
        if practice==0:
            return set(STEPS[0]).issubset(INTRO_ALIASES.get(cmd,cmd) for cmd in stream)
        return all(command in stream for command in STEPS[practice])
    return count==prev



def has_work(payload):
    """A first saved command counts even before a lesson is completed."""
    if not payload:
        return False
    import json
    try:
        work=json.loads(payload)
    except (ValueError,TypeError):
        return False
    logs=work.get('terminal') if isinstance(work,dict) else None
    return isinstance(logs,list) and any(isinstance(lines,list) and any(
        isinstance(cmd,str) and cmd.strip() for cmd in lines) for lines in logs[:len(STEPS)])
