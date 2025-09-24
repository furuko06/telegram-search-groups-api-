import sqlite3
import json
import time
from datetime import datetime
from flask import Flask, jsonify, request
from flask_caching import Cache

app = Flask(__name__)
app.config['CACHE_TYPE'] = 'SimpleCache'
app.config['CACHE_DEFAULT_TIMEOUT'] = 3600  # 1 hora
cache = Cache(app)

# Configuración de la base de datos
def init_db():
    conn = sqlite3.connect('telegram_links.db')
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS search_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT NOT NULL,
            link_type TEXT NOT NULL,
            url TEXT UNIQUE NOT NULL,
            title TEXT,
            description TEXT,
            members_count INTEGER,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT NOT NULL,
            search_count INTEGER DEFAULT 1,
            last_searched TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

class DatabaseManager:
    def __init__(self):
        self.conn = sqlite3.connect('telegram_links.db', check_same_thread=False)
    
    def save_result(self, keyword, link_type, url, title=None, description=None):
        c = self.conn.cursor()
        try:
            c.execute('''
                INSERT OR REPLACE INTO search_results 
                (keyword, link_type, url, title, description, last_updated)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (keyword, link_type, url, title, description, datetime.now()))
            
            self.conn.commit()
        except Exception as e:
            print(f"Database error: {e}")
    
    def get_cached_results(self, keyword, link_type=None):
        c = self.conn.cursor()
        
        if link_type:
            c.execute('''
                SELECT * FROM search_results 
                WHERE keyword LIKE ? AND link_type = ?
                ORDER BY last_updated DESC
            ''', (f'%{keyword}%', link_type))
        else:
            c.execute('''
                SELECT * FROM search_results 
                WHERE keyword LIKE ? 
                ORDER BY last_updated DESC
            ''', (f'%{keyword}%',))
        
        return c.fetchall()
    
    def update_search_history(self, keyword):
        c = self.conn.cursor()
        c.execute('''
            INSERT INTO search_history (keyword, last_searched)
            VALUES (?, ?)
            ON CONFLICT(keyword) DO UPDATE SET 
            search_count = search_count + 1,
            last_searched = ?
        ''', (keyword, datetime.now(), datetime.now()))
        
        self.conn.commit()

@app.route('/api/v1/search', methods=['GET'])
@cache.cached(timeout=1800, query_string=True)
def search_telegram():
    keyword = request.args.get('q', '').strip()
    link_type = request.args.get('type', 'all')
    limit = int(request.args.get('limit', 50))
    
    if not keyword:
        return jsonify({'error': 'Query parameter "q" is required'}), 400
    
    db = DatabaseManager()
    db.update_search_history(keyword)
    
    # Aquí integrarías tu lógica de búsqueda
    results = db.get_cached_results(keyword, link_type if link_type != 'all' else None)
    
    formatted_results = []
    for result in results[:limit]:
        formatted_results.append({
            'id': result[0],
            'keyword': result[1],
            'type': result[2],
            'url': result[3],
            'title': result[4],
            'description': result[5],
            'members_count': result[6],
            'last_updated': result[7]
        })
    
    return jsonify({
        'query': keyword,
        'type': link_type,
        'total_results': len(results),
        'results': formatted_results
    })

@app.route('/api/v1/popular-searches', methods=['GET'])
def popular_searches():
    db = DatabaseManager()
    c = db.conn.cursor()
    
    c.execute('''
        SELECT keyword, search_count 
        FROM search_history 
        ORDER BY search_count DESC 
        LIMIT 10
    ''')
    
    popular = [{'keyword': row[0], 'count': row[1]} for row in c.fetchall()]
    
    return jsonify({'popular_searches': popular})

# Inicializar la base de datos
init_db()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
