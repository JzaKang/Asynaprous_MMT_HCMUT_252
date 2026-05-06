import json
import socket
from datetime import datetime
from daemon import *

messages = {}
unread_chats = set()
active_chat_peer = None
app = AsynapRous()
app.config = {}

def get_chat_key(peer_id1, peer_id2):
    id1 = int(peer_id1)
    id2 = int(peer_id2)
    return f"{min(id1, id2)}_{max(id1, id2)}"

def save_message(chat_key, from_peer_id, message, timestamp):
    if chat_key not in messages:
        messages[chat_key] = []
    messages[chat_key].append({
        'from': from_peer_id,
        'data': message,
        'timestamp': timestamp
    })

def register_with_tracker(peer_ip, peer_port):
    config = app.config
    sock = socket.socket()
    sock.connect((config['tracker_ip'], config['tracker_port']))
    
    data = json.dumps({'ip': peer_ip, 'port': peer_port})
    request = (f"POST /submit-info HTTP/1.1\r\n"
              f"Host: {config['tracker_ip']}:{config['tracker_port']}\r\n"
              f"Content-Type: application/json\r\n"
              f"Content-Length: {len(data)}\r\n\r\n"
              f"{data}")
    
    sock.sendall(request.encode('utf-8'))
    response = sock.recv(4096).decode('utf-8')
    sock.close()
    
    return response

def get_peer_list():
    config = app.config
    sock = socket.socket()
    sock.connect((config['tracker_ip'], config['tracker_port']))
    
    request = (f"GET /get-list HTTP/1.1\r\n"
              f"Host: {config['tracker_ip']}:{config['tracker_port']}\r\n\r\n")
    sock.sendall(request.encode('utf-8'))
    response = sock.recv(4096).decode('utf-8')
    sock.close()
    
    _, body = response.split('\r\n\r\n', 1)
    data = json.loads(body)
    return data['peers']

def send_to_peer(peer_ip, peer_port, message_data):
    try:
        sock = socket.socket()
        sock.connect((peer_ip, peer_port))
        
        data = json.dumps(message_data)
        request = (f"POST /send-peer HTTP/1.1\r\n"
                  f"Host: {peer_ip}:{peer_port}\r\n"
                  f"Content-Type: application/json\r\n"
                  f"Content-Length: {len(data)}\r\n\r\n"
                  f"{data}")
        
        sock.sendall(request.encode('utf-8'))
        response = sock.recv(4096).decode('utf-8')
        sock.close()
        return 'success' in response.lower()
    except:
        return False

@app.route('/', methods=['GET'])
@app.route('/index.html', methods=['GET'])
def serve_index(headers, body):
    return None

@app.route('/api/me', methods=['GET'])
def api_me(headers, body):
    peer_id = app.config.get('peer_id')
    if peer_id is not None:
        peer_id = int(peer_id)
    return json.dumps({'status': 'success', 'peer_id': peer_id})

@app.route('/api/peers', methods=['GET'])
def api_peers(headers, body):
    peer_id = app.config.get('peer_id')
    if peer_id is not None:
        peer_id = int(peer_id)
    all_peers = get_peer_list()
    filtered_peers = [p for p in all_peers if p.get('peer_id') != peer_id]
    
    for p in filtered_peers:
        p['unread'] = p['peer_id'] in unread_chats

    return json.dumps({'status': 'success', 'peers': filtered_peers})

@app.route('/api/chat', methods=['POST'])
def api_chat_messages(headers, body):
    try:
        peer_id = app.config.get('peer_id')
        
        peer_id = int(peer_id)
        data = json.loads(body) if body else {}
        
        global active_chat_peer
        active_chat_peer = None
        
        channel_id = data.get('channel_id')
        if channel_id:
            chat_key = f"channel_{channel_id}"
            return json.dumps({'status': 'success', 'messages': messages.get(chat_key, [])})

        target_peer_id = data.get('peer_id')
        
        if target_peer_id is not None:
            target_peer_id = int(target_peer_id)
            active_chat_peer = target_peer_id
            if target_peer_id in unread_chats:
                unread_chats.remove(target_peer_id)
                
            chat_key = get_chat_key(peer_id, target_peer_id)
            return json.dumps({'status': 'success', 'messages': messages.get(chat_key, [])})
            
        return json.dumps({'status': 'success', 'messages': []})
    except Exception as e:
        return json.dumps({'status': 'error', 'error': str(e)})

@app.route('/api/send', methods=['POST'])
def api_send(headers, body):
    try:
        data = json.loads(body)
        message = data.get('message', '')
        target_peer_id = data.get('target_peer_id')
        channel_id = data.get('channel_id')
        peer_id = app.config.get('peer_id')
        
        peer_id = int(peer_id)
        if target_peer_id is not None:
            target_peer_id = int(target_peer_id)
        
        msg_data = {
            'from': peer_id,
            'data': message,
            'timestamp': datetime.now().isoformat()
        }
        
        timestamp = msg_data['timestamp']
        
        if channel_id:
            # Channel Message
            chat_key = f"channel_{channel_id}"
            save_message(chat_key, peer_id, message, timestamp)
            
            msg_data['channel_id'] = channel_id
            peers = get_peer_list()
            for peer in peers:
                if peer.get('peer_id') != peer_id:
                    send_to_peer(peer['ip'], peer['port'], msg_data)

        elif target_peer_id is not None:
            # Direct Message
            chat_key = get_chat_key(peer_id, target_peer_id)
            save_message(chat_key, peer_id, message, timestamp)

            peers = get_peer_list()
            if target_peer_id != peer_id:
                for peer in peers:
                    if peer.get('peer_id') == target_peer_id:
                        send_to_peer(peer['ip'], peer['port'], msg_data)
                        break
        else:
            # Broadcast
            peers = get_peer_list()
            for peer in peers:
                if peer.get('peer_id') != peer_id:
                    chat_key = get_chat_key(peer_id, peer['peer_id'])
                    save_message(chat_key, peer_id, message, timestamp)
                    send_to_peer(peer['ip'], peer['port'], msg_data)
        return json.dumps({'status': 'success'})
        
    except Exception as e:
        return json.dumps({'status': 'error', 'error': str(e)})

@app.route('/send-peer', methods=['POST'])
def receive_message(headers, body):
    try:
        data = json.loads(body)
        peer_id = app.config.get('peer_id')
        
        peer_id = int(peer_id)
        from_peer_id = int(data['from'])
        
        channel_id = data.get('channel_id')
        
        if not channel_id and active_chat_peer != from_peer_id:
            unread_chats.add(from_peer_id)
        
        if channel_id:
            chat_key = f"channel_{channel_id}"
        else:
            chat_key = get_chat_key(peer_id, from_peer_id)
            
        save_message(chat_key, from_peer_id, data['data'], data.get('timestamp', datetime.now().isoformat()))
        return json.dumps({'status': 'success'})
    except Exception as e:
        return json.dumps({'status': 'error', 'error': str(e)})