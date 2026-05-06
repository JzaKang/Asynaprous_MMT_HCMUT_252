# CO3094 AsynApRous


## Run: Non-blocking demo
```
python demo_non_blocking.py --mode threading --server-port 9101
python demo_non_blocking.py --mode callback --server-port 9102
python demo_non_blocking.py --mode coroutine --server-port 9103

python demo_non_blocking.py --server-port 9103
```
This intends to run the simulation script of the nonblock communication

## Run: Task 1 (HTTP + Cookies)

### Option A: Direct backend
```powershell
python start_backend.py --server-ip 127.0.0.1 --server-port 9000
```
Open:
- `http://127.0.0.1:9000/login`
- Login with `admin / password`
- After login, visit `http://127.0.0.1:9000/`

### Option B: Through proxy
1) Edit `config/proxy.conf` (replace IPs with `127.0.0.1`):
```conf
host "127.0.0.1:8080" {
    proxy_pass http://127.0.0.1:9000;
}
```

2) Start backend and proxy:
```powershell
python start_backend.py --server-ip 127.0.0.1 --server-port 9000
python start_proxy.py --server-ip 127.0.0.1 --server-port 8080
```
Open:
- `http://127.0.0.1:8080/login`

## Run: Task 2 (P2P Chat)

### 1) Start tracker
```powershell
python start_tracker.py --ip 127.0.0.1 --port 9000
```

### 2) Start multiple peers (each in a new terminal). For example with 3 peers:
```powershell
python start_peer.py --peer-ip 127.0.0.1 --peer-port 9001 --tracker-ip 127.0.0.1 --tracker-port 9000
python start_peer.py --peer-ip 127.0.0.1 --peer-port 9002 --tracker-ip 127.0.0.1 --tracker-port 9000
python start_peer.py --peer-ip 127.0.0.1 --peer-port 9003 --tracker-ip 127.0.0.1 --tracker-port 9000
```

### 3) Open chat UI
For each peer:
- `http://127.0.0.1:9001/login`
- `http://127.0.0.1:9002/login`
- `http://127.0.0.1:9003/login`

Login with `admin / password`.

