from flask import Flask, jsonify, request
import hashlib
import json
from time import time

class Blockchain:
    def __init__(self):
        self.chain = []
        self.current_transactions = []
        self.new_block(previous_hash='1', proof=100)

    def new_block(self, proof, previous_hash=None):
        block = {
            'index': len(self.chain) + 1,
            'timestamp': time(),
            'transactions': self.current_transactions,
            'proof': proof,
            'previous_hash': previous_hash or self.hash(self.chain[-1]),
        }
        self.current_transactions = []
        self.chain.append(block)
        return block

    def add_health_record(self, patient_id, heart_rate, spo2, bp, temperature, ml_insights=None):
        record = {
            'patient_id': patient_id,
            'heart_rate': heart_rate,
            'spo2': spo2,
            'bp': bp,
            'temperature': temperature,
            'timestamp': time()
        }

        if ml_insights:
            record['ml_insights'] = ml_insights

        self.current_transactions.append(record)
        return self.last_block['index'] + 1


    @staticmethod
    def hash(block):
        block_string = json.dumps(block, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    @property
    def last_block(self):
        return self.chain[-1]

app = Flask(__name__)
blockchain = Blockchain()


@app.route('/health/add', methods=['POST'])
def add_health():
    values = request.get_json()

    required = ['patient_id', 'heart_rate', 'spo2', 'bp', 'temperature']
    if values is None:
        return jsonify({'error': 'No JSON received'}), 400

    if not all(k in values for k in required):
        return jsonify({'error': 'Missing health data', 'received': values}), 400

    index = blockchain.add_health_record(
        values['patient_id'],
        values['heart_rate'],
        values['spo2'],
        values['bp'],
        values['temperature'],
        {
            'confidence': values.get('ml_confidence'),
            'alerts': values.get('alerts', []),
            'suggestions': values.get('suggestions', [])
        }
    )

    block = blockchain.new_block(proof=12345)

    return jsonify({
        'message': 'Anomaly health record added and mined successfully',
        'transaction_target_block': index,
        'mined_block_index': block['index'],
        'block_hash': blockchain.hash(block)
    }), 201


@app.route('/mine', methods=['GET'])
def mine():
    block = blockchain.new_block(proof=12345)
    return jsonify(block), 200

@app.route('/chain', methods=['GET'])
def chain():
    return jsonify({
        'chain': blockchain.chain,
        'length': len(blockchain.chain)
    }), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
