# app.py
import os
import json
import hashlib
import time
from uuid import uuid4
from urllib.parse import urlparse

import requests
from flask import Flask, jsonify, request

DATA_DIR = "/app/data"
DATA_FILE = os.path.join(DATA_DIR, "blockchain.json")

class Blockchain:
    def __init__(self):
        self.chain = []
        self.current_transactions = []
        self.nodes = set()

        if not os.path.exists(DATA_DIR):
            os.makedirs(DATA_DIR, exist_ok=True)

        if os.path.exists(DATA_FILE):
            self.load_chain()
        else:
            # create genesis block
            self.new_block(previous_hash='1', nonce=100)

    def save_chain(self):
        with open(DATA_FILE, "w") as f:
            json.dump(self.chain, f, indent=2)

    def load_chain(self):
        with open(DATA_FILE, "r") as f:
            self.chain = json.load(f)

    def register_node(self, address):
        parsed = urlparse(address)
        if parsed.netloc:
            self.nodes.add(parsed.scheme + "://" + parsed.netloc)
        elif parsed.path:
            self.nodes.add("http://" + parsed.path)
        else:
            raise ValueError("Invalid URL")

    def valid_chain(self, chain):
        last_block = chain[0]
        current_index = 1
        while current_index < len(chain):
            block = chain[current_index]
            # check previous_hash
            last_block_hash = self.hash(last_block)
            if block['previous_hash'] != last_block_hash:
                return False
            # check proof (simple)
            if not self.valid_proof(last_block['nonce'], block['nonce'], last_block_hash):
                return False
            last_block = block
            current_index += 1
        return True

    def resolve_conflicts(self):
        neighbours = self.nodes
        new_chain = None
        max_length = len(self.chain)

        for node in neighbours:
            try:
                resp = requests.get(f"{node}/chain", timeout=3)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                length = data['length']
                chain = data['chain']
                if length > max_length and self.valid_chain(chain):
                    max_length = length
                    new_chain = chain
            except requests.RequestException:
                continue

        if new_chain:
            self.chain = new_chain
            self.save_chain()
            return True
        return False

    def new_block(self, nonce, previous_hash=None):
        block = {
            'index': len(self.chain) + 1,
            'timestamp': time.time(),
            'transactions': self.current_transactions.copy(),
            'nonce': nonce,
            'previous_hash': previous_hash or self.hash(self.chain[-1]),
        }
        self.current_transactions = []
        self.chain.append(block)
        self.save_chain()
        return block

    def new_transaction(self, device_id, patient_id, data_payload, timestamp=None):
        tx = {
            'tx_id': str(uuid4()),
            'device_id': device_id,
            'patient_id': patient_id,
            'data': data_payload,
            'timestamp': timestamp or time.time()
        }
        self.current_transactions.append(tx)
        return self.last_block['index'] + 1

    @property
    def last_block(self):
        return self.chain[-1]

    @staticmethod
    def hash(block):
        block_string = json.dumps(block, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def proof_of_work(self, last_nonce, last_hash, difficulty=4):
        nonce = 0
        while True:
            if self.valid_proof(last_nonce, nonce, last_hash, difficulty):
                return nonce
            nonce += 1

    @staticmethod
    def valid_proof(last_nonce, nonce, last_hash, difficulty=4):
        guess = f"{last_nonce}{nonce}{last_hash}".encode()
        guess_hash = hashlib.sha256(guess).hexdigest()
        return guess_hash[:difficulty] == "0" * difficulty

# Flask app
app = Flask(__name__)
node_id = str(uuid4()).replace('-', '')
blockchain = Blockchain()

@app.route('/', methods=['GET'])
def index():
    return jsonify({'message': 'Smart Healthcare Blockchain Node', 'node_id': node_id, 'peers': list(blockchain.nodes)}), 200

@app.route('/transactions/new', methods=['POST'])
def add_transaction():
    values = request.get_json(force=True)
    required = ['device_id', 'patient_id', 'data']
    if not all(k in values for k in required):
        return 'Missing values', 400
    index = blockchain.new_transaction(values['device_id'], values['patient_id'], values['data'], values.get('timestamp'))
    return jsonify({'message': f'Transaction will be added to Block {index}'}), 201

@app.route('/mine', methods=['GET'])
def mine():
    last_block = blockchain.last_block
    last_nonce = last_block['nonce']
    last_hash = blockchain.hash(last_block)
    difficulty = int(request.args.get('difficulty', 4))
    nonce = blockchain.proof_of_work(last_nonce, last_hash, difficulty=difficulty)

    # optional reward tx
    blockchain.new_transaction(device_id="0", patient_id="system", data_payload={"reward":1, "mined_by": node_id})

    block = blockchain.new_block(nonce)
    response = {
        'message': 'New Block Forged',
        'index': block['index'],
        'transactions': block['transactions'],
        'nonce': block['nonce'],
        'previous_hash': block['previous_hash'],
    }
    return jsonify(response), 200

@app.route('/chain', methods=['GET'])
def full_chain():
    return jsonify({'chain': blockchain.chain, 'length': len(blockchain.chain)}), 200

@app.route('/nodes/register', methods=['POST'])
def register_nodes():
    values = request.get_json(force=True)
    nodes = values.get('nodes')
    if nodes is None:
        return "Error: supply a list of nodes", 400
    for node in nodes:
        try:
            blockchain.register_node(node)
        except ValueError:
            continue
    return jsonify({'message': 'New nodes added', 'total_nodes': list(blockchain.nodes)}), 201

@app.route('/nodes/resolve', methods=['GET'])
def consensus():
    replaced = blockchain.resolve_conflicts()
    if replaced:
        return jsonify({'message': 'Our chain was replaced', 'new_chain': blockchain.chain}), 200
    return jsonify({'message': 'Our chain is authoritative', 'chain': blockchain.chain}), 200

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
