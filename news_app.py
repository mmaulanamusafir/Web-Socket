import json
import os
import asyncio
import websockets
import requests
from bs4 import BeautifulSoup
from datetime import datetime
import threading
import time
import re

# ==================== KONFIGURASI ====================
DATA_FILE = "news_data.json"
WS_URL = "ws://localhost:8765"

# Multiple news sources
NEWS_SOURCES = {
    "cnn": {
        "url": "https://www.cnnindonesia.com/",
        "name": "CNN Indonesia"
    },
    "kompas": {
        "url": "https://www.kompas.com/",
        "name": "Kompas.com"
    },
    "detik": {
        "url": "https://www.detik.com/",
        "name": "Detik.com"
    },
    "tempo": {
        "url": "https://www.tempo.co/",
        "name": "Tempo.co"
    },
    "liputan6": {
        "url": "https://www.liputan6.com/",
        "name": "Liputan6"
    }
}

connected_clients = set()
scraping_in_progress = False

# ==================== FUNGSI CRUD ====================

def load_data():
    """Load data from JSON file"""
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def save_data(data):
    """Save data to JSON file"""
    with open(DATA_FILE, "w", encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def tambah_berita(judul, deskripsi="", link="", sumber="Manual"):
    """Tambah berita baru (CREATE)"""
    data = load_data()
    new_id = f"NEWS-{int(time.time())}"
    new_item = {
        "id": new_id,
        "judul": judul,
        "deskripsi": deskripsi,
        "link": link,
        "sumber": sumber,
        "source_type": "manual",
        "created_at": str(datetime.now())
    }
    data.append(new_item)
    save_data(data)
    return new_item

def lihat_semua_berita():
    """Lihat semua berita (READ)"""
    return load_data()

def update_berita(item_id, judul_baru, deskripsi_baru):
    """Update berita (UPDATE)"""
    data = load_data()
    for item in data:
        if item.get("id") == item_id:
            item["judul"] = judul_baru
            item["deskripsi"] = deskripsi_baru
            item["updated_at"] = str(datetime.now())
            save_data(data)
            return item
    return None

def hapus_berita(item_id):
    """Hapus berita (DELETE)"""
    data = load_data()
    new_data = [item for item in data if item.get("id") != item_id]
    if len(new_data) < len(data):
        save_data(new_data)
        return True
    return False

def get_statistik():
    """Get statistics"""
    data = load_data()
    total = len(data)
    scraping_count = len([d for d in data if d.get('source_type') == 'scraping'])
    manual_count = total - scraping_count
    
    # Hitung per sumber berita
    sources = {}
    for item in data:
        src = item.get('sumber', 'Unknown')
        sources[src] = sources.get(src, 0) + 1
    
    return {
        "total": total,
        "scraping": scraping_count,
        "manual": manual_count,
        "sources": sources
    }

# ==================== FUNGSI SCRAPING BERITA ====================

def scrape_cnn():
    """Scrape news from CNN Indonesia"""
    print(f"  📰 Scraping CNN Indonesia...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept-Language': 'id-ID,id;q=0.9'
    }
    
    try:
        response = requests.get(NEWS_SOURCES["cnn"]["url"], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        news_list = []
        
        # Try multiple selectors for CNN
        articles = soup.find_all('article')[:10]
        if not articles:
            articles = soup.find_all('div', class_='flex-column')[:10]
        if not articles:
            articles = soup.find_all('a', class_='flex')[:10]
        
        for idx, article in enumerate(articles):
            try:
                # Find title
                title_elem = article.find('h2') or article.find('h3') or article.find('span', class_='title')
                if not title_elem:
                    title_elem = article.find('a')
                
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                if not title or len(title) < 10:
                    continue
                
                # Find link
                link_elem = article.find('a')
                link = link_elem.get('href') if link_elem else ""
                if link and link.startswith('/'):
                    link = "https://www.cnnindonesia.com" + link
                
                # Find description
                desc_elem = article.find('p')
                description = desc_elem.get_text(strip=True)[:200] if desc_elem else ""
                
                news_list.append({
                    "judul": title,
                    "deskripsi": description,
                    "link": link,
                    "sumber": "CNN Indonesia",
                    "kategori": "Nasional"
                })
                print(f"    ✓ {title[:50]}...")
                
            except Exception as e:
                continue
        
        return news_list
        
    except Exception as e:
        print(f"    ❌ CNN error: {e}")
        return []

def scrape_kompas():
    """Scrape news from Kompas.com"""
    print(f"  📰 Scraping Kompas.com...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        response = requests.get(NEWS_SOURCES["kompas"]["url"], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        news_list = []
        
        # Kompas selectors
        articles = soup.find_all('div', class_='article__title')[:10]
        if not articles:
            articles = soup.find_all('div', class_='article__list')[:10]
        
        for idx, article in enumerate(articles):
            try:
                title_elem = article.find('h3') or article.find('h2')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                if not title or len(title) < 10:
                    continue
                
                link_elem = article.find('a')
                link = link_elem.get('href') if link_elem else ""
                
                # Find description
                desc_elem = article.find('p')
                description = desc_elem.get_text(strip=True)[:200] if desc_elem else ""
                
                news_list.append({
                    "judul": title,
                    "deskripsi": description,
                    "link": link,
                    "sumber": "Kompas.com",
                    "kategori": "Nasional"
                })
                print(f"    ✓ {title[:50]}...")
                
            except Exception as e:
                continue
        
        return news_list
        
    except Exception as e:
        print(f"    ❌ Kompas error: {e}")
        return []

def scrape_detik():
    """Scrape news from Detik.com"""
    print(f"  📰 Scraping Detik.com...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        response = requests.get(NEWS_SOURCES["detik"]["url"], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        news_list = []
        
        # Detik selectors
        articles = soup.find_all('article')[:10]
        if not articles:
            articles = soup.find_all('div', class_='media')[:10]
        
        for idx, article in enumerate(articles):
            try:
                title_elem = article.find('h2') or article.find('h3') or article.find('a', class_='title')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                if not title or len(title) < 10:
                    continue
                
                link_elem = article.find('a')
                link = link_elem.get('href') if link_elem else ""
                if link and not link.startswith('http'):
                    link = "https://www.detik.com" + link
                
                news_list.append({
                    "judul": title,
                    "deskripsi": "",
                    "link": link,
                    "sumber": "Detik.com",
                    "kategori": "Nasional"
                })
                print(f"    ✓ {title[:50]}...")
                
            except Exception as e:
                continue
        
        return news_list
        
    except Exception as e:
        print(f"    ❌ Detik error: {e}")
        return []

def scrape_tempo():
    """Scrape news from Tempo.co"""
    print(f"  📰 Scraping Tempo.co...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        response = requests.get(NEWS_SOURCES["tempo"]["url"], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        news_list = []
        
        articles = soup.find_all('div', class_='card')[:10]
        if not articles:
            articles = soup.find_all('article')[:10]
        
        for idx, article in enumerate(articles):
            try:
                title_elem = article.find('h2') or article.find('h3')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                if not title or len(title) < 10:
                    continue
                
                link_elem = article.find('a')
                link = link_elem.get('href') if link_elem else ""
                
                news_list.append({
                    "judul": title,
                    "deskripsi": "",
                    "link": link,
                    "sumber": "Tempo.co",
                    "kategori": "Nasional"
                })
                print(f"    ✓ {title[:50]}...")
                
            except Exception as e:
                continue
        
        return news_list
        
    except Exception as e:
        print(f"    ❌ Tempo error: {e}")
        return []

def scrape_liputan6():
    """Scrape news from Liputan6.com"""
    print(f"  📰 Scraping Liputan6...")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        response = requests.get(NEWS_SOURCES["liputan6"]["url"], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        news_list = []
        
        articles = soup.find_all('article')[:10]
        if not articles:
            articles = soup.find_all('div', class_='articles--list')[:10]
        
        for idx, article in enumerate(articles):
            try:
                title_elem = article.find('h4') or article.find('h3') or article.find('a', class_='articles--list--title')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                if not title or len(title) < 10:
                    continue
                
                link_elem = article.find('a')
                link = link_elem.get('href') if link_elem else ""
                
                news_list.append({
                    "judul": title,
                    "deskripsi": "",
                    "link": link,
                    "sumber": "Liputan6",
                    "kategori": "Nasional"
                })
                print(f"    ✓ {title[:50]}...")
                
            except Exception as e:
                continue
        
        return news_list
        
    except Exception as e:
        print(f"    ❌ Liputan6 error: {e}")
        return []

def scrape_all_news():
    """Scrape all news sources"""
    all_news = []
    
    print("\n📰 Starting news scraping...")
    
    # Scrape from each source
    cnn_news = scrape_cnn()
    all_news.extend(cnn_news)
    
    kompas_news = scrape_kompas()
    all_news.extend(kompas_news)
    
    detik_news = scrape_detik()
    all_news.extend(detik_news)
    
    tempo_news = scrape_tempo()
    all_news.extend(tempo_news)
    
    liputan6_news = scrape_liputan6()
    all_news.extend(liputan6_news)
    
    return all_news

def merge_scraped_news(news_data):
    """Merge scraped news without duplicates"""
    if not news_data:
        return 0
    
    existing_data = load_data()
    existing_titles = {item.get('judul') for item in existing_data if isinstance(item, dict)}
    
    count_added = 0
    for item in news_data:
        if item['judul'] not in existing_titles:
            new_item = {
                "id": f"NEWS-{int(time.time())}-{count_added}",
                "judul": item['judul'],
                "deskripsi": item.get('deskripsi', ''),
                "link": item.get('link', ''),
                "sumber": item.get('sumber', 'Unknown'),
                "kategori": item.get('kategori', 'Umum'),
                "source_type": "scraping",
                "scraped_at": str(datetime.now())
            }
            existing_data.append(new_item)
            count_added += 1
    
    save_data(existing_data)
    return count_added

async def run_news_scraping():
    """Run news scraping and broadcast results"""
    global scraping_in_progress
    
    if scraping_in_progress:
        return {"status": "error", "message": "Scraping already in progress"}
    
    scraping_in_progress = True
    
    try:
        # Send start notification
        await broadcast({
            "type": "scrape_status",
            "status": "start",
            "message": "News scraping started from all sources...",
            "timestamp": str(datetime.now())
        })
        
        # Perform scraping
        scraped_data = scrape_all_news()
        
        if scraped_data:
            # Merge to database
            count_added = merge_scraped_news(scraped_data)
            
            # Broadcast each new item
            for item in scraped_data[:10]:  # Broadcast first 10
                await broadcast({
                    "type": "scrape_result",
                    "data": {
                        "judul": item['judul'],
                        "deskripsi": item.get('deskripsi', ''),
                        "sumber": item.get('sumber', ''),
                        "link": item.get('link', ''),
                        "scraped_at": str(datetime.now())
                    },
                    "timestamp": str(datetime.now())
                })
            
            # Send completion notification
            result = {
                "type": "scrape_complete",
                "status": "complete",
                "message": f"Scraping completed! Added {count_added} new news items",
                "total_scraped": len(scraped_data),
                "new_items": count_added,
                "timestamp": str(datetime.now())
            }
            await broadcast(result)
            
            # Broadcast updated stats
            await broadcast({
                "type": "stats_update",
                "stats": get_statistik(),
                "timestamp": str(datetime.now())
            })
            
            return {"status": "success", "added": count_added, "total": len(scraped_data)}
        else:
            await broadcast({
                "type": "scrape_status",
                "status": "error",
                "message": "No news data scraped",
                "timestamp": str(datetime.now())
            })
            return {"status": "error", "message": "No data scraped"}
            
    finally:
        scraping_in_progress = False

# ==================== WEBSOCKET HANDLER ====================

async def broadcast(data):
    """Broadcast to all connected clients"""
    if connected_clients:
        message = json.dumps(data)
        await asyncio.gather(*[client.send(message) for client in connected_clients], return_exceptions=True)

async def handle_crud_websocket(action, data):
    """Handle CRUD operations via WebSocket"""
    
    if action == "create":
        judul = data.get("judul", "")
        deskripsi = data.get("deskripsi", "")
        sumber = data.get("sumber", "Manual")
        if judul:
            new_item = tambah_berita(judul, deskripsi, "", sumber)
            await broadcast({
                "type": "db_update",
                "action": "create",
                "item": new_item,
                "timestamp": str(datetime.now())
            })
            await broadcast({
                "type": "stats_update",
                "stats": get_statistik()
            })
            return {"status": "success", "item": new_item}
        return {"status": "error", "message": "Judul required"}
    
    elif action == "read":
        data = lihat_semua_berita()
        return {"status": "success", "data": data}
    
    elif action == "update":
        item_id = data.get("id")
        judul = data.get("judul")
        deskripsi = data.get("deskripsi")
        updated = update_berita(item_id, judul, deskripsi)
        if updated:
            await broadcast({
                "type": "db_update",
                "action": "update",
                "item": updated,
                "timestamp": str(datetime.now())
            })
            await broadcast({
                "type": "stats_update",
                "stats": get_statistik()
            })
            return {"status": "success", "item": updated}
        return {"status": "error", "message": "ID not found"}
    
    elif action == "delete":
        item_id = data.get("id")
        deleted = hapus_berita(item_id)
        if deleted:
            await broadcast({
                "type": "db_update",
                "action": "delete",
                "id": item_id,
                "timestamp": str(datetime.now())
            })
            await broadcast({
                "type": "stats_update",
                "stats": get_statistik()
            })
            return {"status": "success", "deleted_id": item_id}
        return {"status": "error", "message": "ID not found"}
    
    elif action == "stats":
        return {"status": "success", "stats": get_statistik()}
    
    return {"status": "error", "message": "Unknown action"}

async def handler(websocket):
    """Handle WebSocket connection"""
    connected_clients.add(websocket)
    print(f"✅ Client connected. Total: {len(connected_clients)}")
    
    try:
        # Send initial data
        db = load_data()
        await websocket.send(json.dumps({
            "type": "init",
            "data": db,
            "stats": get_statistik(),
            "timestamp": str(datetime.now())
        }))
        
        async for message in websocket:
            try:
                request = json.loads(message)
                msg_type = request.get("type")
                
                if msg_type == "ping":
                    await websocket.send(json.dumps({
                        "type": "pong",
                        "timestamp": str(datetime.now())
                    }))
                    
                elif msg_type == "scrape":
                    # Run scraping in background
                    asyncio.create_task(run_news_scraping())
                    await websocket.send(json.dumps({
                        "type": "scrape_triggered",
                        "message": "News scraping started in background",
                        "timestamp": str(datetime.now())
                    }))
                    
                elif msg_type == "crud":
                    result = await handle_crud_websocket(
                        request.get("action"), 
                        request.get("data", {})
                    )
                    await websocket.send(json.dumps({
                        "type": "crud_response",
                        "result": result
                    }))
                    
                elif msg_type == "get_data":
                    db = load_data()
                    await websocket.send(json.dumps({
                        "type": "data_update",
                        "data": db,
                        "stats": get_statistik()
                    }))
                    
            except json.JSONDecodeError:
                print(f"Invalid JSON: {message}")
            except Exception as e:
                print(f"Error handling message: {e}")
                
    except websockets.exceptions.ConnectionClosed:
        print("Client disconnected")
    finally:
        connected_clients.remove(websocket)
        print(f"❌ Client disconnected. Total: {len(connected_clients)}")

# ==================== MENU CRUD (CONSOLE) ====================

def menu_console():
    """Console menu for CRUD operations"""
    while True:
        print("\n" + "="*60)
        print("📰 MENU CRUD - MANAJEMEN BERITA")
        print("="*60)
        print("1. Tambah berita manual")
        print("2. Lihat semua berita")
        print("3. Update berita")
        print("4. Hapus berita")
        print("5. Lihat statistik")
        print("6. Jalankan scraping berita")
        print("7. Keluar")
        
        pilih = input("\nPilihan (1-7): ").strip()
        
        if pilih == "1":
            judul = input("Judul Berita: ")
            deskripsi = input("Deskripsi: ")
            sumber = input("Sumber (Enter untuk 'Manual'): ") or "Manual"
            item = tambah_berita(judul, deskripsi, "", sumber)
            print(f"✅ Berita '{judul}' berhasil ditambahkan!")
            print(f"   ID: {item['id']}")
            
        elif pilih == "2":
            data = lihat_semua_berita()
            if not data:
                print("📭 Tidak ada data berita")
            else:
                print("\n--- DAFTAR BERITA ---")
                for idx, item in enumerate(data[-20:], 1):  # Show last 20
                    print(f"\n{idx}. ID: {item.get('id', 'N/A')}")
                    print(f"   Judul: {item.get('judul', '-')}")
                    print(f"   Deskripsi: {item.get('deskripsi', '-')[:100]}...")
                    print(f"   Sumber: {item.get('sumber', '-')}")
                    print(f"   Dibuat: {item.get('created_at', item.get('scraped_at', '-'))}")
                    
        elif pilih == "3":
            item_id = input("ID yang akan diupdate: ")
            judul = input("Judul baru: ")
            deskripsi = input("Deskripsi baru: ")
            updated = update_berita(item_id, judul, deskripsi)
            if updated:
                print(f"✅ Berita berhasil diupdate!")
            else:
                print("❌ ID tidak ditemukan")
                
        elif pilih == "4":
            item_id = input("ID yang akan dihapus: ")
            deleted = hapus_berita(item_id)
            if deleted:
                print(f"✅ Berita berhasil dihapus!")
            else:
                print("❌ ID tidak ditemukan")
                
        elif pilih == "5":
            stats = get_statistik()
            print("\n📊 STATISTIK BERITA")
            print(f"   Total berita: {stats['total']}")
            print(f"   Berita hasil scraping: {stats['scraping']}")
            print(f"   Berita manual: {stats['manual']}")
            print("\n   📰 Per Sumber:")
            for src, count in stats.get('sources', {}).items():
                print(f"      - {src}: {count} berita")
            
        elif pilih == "6":
            print("\n🚀 Menjalankan scraping berita dari semua sumber...")
            result = asyncio.run(run_news_scraping())
            if result.get('status') == 'success':
                print(f"✅ Scraping selesai! Added {result.get('added', 0)} berita baru")
            else:
                print(f"❌ {result.get('message', 'Scraping failed')}")
                
        elif pilih == "7":
            print("👋 Keluar...")
            break
        else:
            print("⚠️ Pilihan tidak valid")

# ==================== WEBSOCKET SERVER ====================

async def run_websocket_server():
    """Run WebSocket server"""
    async with websockets.serve(handler, "localhost", 8765):
        print("="*60)
        print("📰 WebSocket Server - NEWS SCRAPING + CRUD")
        print("📍 ws://localhost:8765")
        print("📁 Data file: news_data.json")
        print("="*60)
        print("\n🌐 Open client_news.html in browser for real-time dashboard")
        print("📰 News Sources: CNN, Kompas, Detik, Tempo, Liputan6")
        print("💻 Run menu CRUD in console")
        print("="*60)
        await asyncio.Future()

# ==================== MAIN ====================

def main():
    """Main function - run both WebSocket server and console menu"""
    
    # Start WebSocket server in background thread
    def run_server():
        asyncio.run(run_websocket_server())
    
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    # Wait a bit for server to start
    time.sleep(2)
    
    # Run console menu
    menu_console()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Program stopped by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")