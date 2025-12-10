#!/usr/bin/env python3
"""
🎬 YouTube Downloader Pro
⚡ Final corrected and integrated version
📱 Auto-adaptive screen + Real data
👨‍💻 Made by: YST
"""

import os
import sys
import json
import threading
import queue
import sqlite3
import time
from pathlib import Path
from datetime import datetime
import subprocess
import shutil

# ==================== INSTALL REQUIRED PACKAGES ====================
REQUIRED_PACKAGES = ['yt-dlp', 'kivy']

def install_packages():
    """Automatically install required packages"""
    import importlib
    import subprocess
    
    for package in REQUIRED_PACKAGES:
        try:
            if package == 'yt-dlp':
                import yt_dlp
            elif package == 'kivy':
                import kivy
            print(f"✅ {package} already installed")
        except ImportError:
            print(f"📦 Installing {package}...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
                print(f"✅ Successfully installed {package}")
            except:
                print(f"❌ Failed to install {package}")

# Try installation
try:
    install_packages()
except:
    pass

# ==================== IMPORT LIBRARIES ====================
from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.dropdown import DropDown
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import StringProperty, NumericProperty, ListProperty, BooleanProperty
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.slider import Slider
from kivy.uix.spinner import Spinner
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.image import AsyncImage, Image

# Set window size for all screens
Window.minimum_width = 300
Window.minimum_height = 500

# ==================== DATABASE ====================
class Database:
    def __init__(self):
        self.db_path = 'youtube_downloader.db'
        self.init_database()
    
    def init_database(self):
        """Initialize database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Downloads table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                title TEXT,
                file_path TEXT,
                quality TEXT,
                format TEXT,
                file_size REAL,
                download_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'completed'
            )
        ''')
        
        # Settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE NOT NULL,
                value TEXT
            )
        ''')
        
        # Insert default settings
        default_settings = [
            ('download_path', str(Path.home() / 'Downloads')),
            ('default_quality', '1080p'),
            ('default_format', 'mp4'),
            ('max_concurrent_downloads', '3'),
            ('auto_extract_audio', 'false'),
            ('dark_mode', 'false')
        ]
        
        for key, value in default_settings:
            cursor.execute('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', (key, value))
        
        conn.commit()
        conn.close()
    
    def add_download(self, url, title, file_path, quality, format_type, file_size):
        """Add new download to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO downloads (url, title, file_path, quality, format, file_size)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (url, title, file_path, quality, format_type, file_size))
        
        conn.commit()
        conn.close()
    
    def get_downloads(self, limit=50):
        """Get download history"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM downloads 
            ORDER BY download_date DESC 
            LIMIT ?
        ''', (limit,))
        
        downloads = cursor.fetchall()
        conn.close()
        
        return downloads
    
    def get_setting(self, key, default=None):
        """Get setting"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
        result = cursor.fetchone()
        conn.close()
        
        return result[0] if result else default
    
    def update_setting(self, key, value):
        """Update setting"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO settings (key, value)
            VALUES (?, ?)
        ''', (key, value))
        
        conn.commit()
        conn.close()
    
    def get_statistics(self):
        """Get real statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Total downloads
        cursor.execute('SELECT COUNT(*) FROM downloads')
        total_downloads = cursor.fetchone()[0] or 0
        
        # Total size
        cursor.execute('SELECT SUM(file_size) FROM downloads')
        total_size = cursor.fetchone()[0] or 0
        
        # Last download
        cursor.execute('SELECT title, download_date FROM downloads ORDER BY download_date DESC LIMIT 1')
        last_download = cursor.fetchone()
        
        conn.close()
        
        return {
            'total_downloads': total_downloads,
            'total_size': total_size,
            'last_download': last_download
        }

# Create database object
db = Database()

# ==================== UTILITY FUNCTIONS ====================
class DownloadManager:
    def __init__(self):
        self.download_queue = queue.Queue()
        self.active_downloads = 0
        self.max_concurrent = int(db.get_setting('max_concurrent_downloads', '3'))
    
    def format_size(self, bytes):
        """Format file size"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if bytes < 1024.0:
                return f"{bytes:.1f} {unit}"
            bytes /= 1024.0
        return f"{bytes:.1f} TB"
    
    def get_video_info(self, url):
        """Get video information"""
        try:
            import yt_dlp
            
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'skip_download': True
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                return {
                    'title': info.get('title', 'Unknown'),
                    'duration': info.get('duration', 0),
                    'view_count': info.get('view_count', 0),
                    'upload_date': info.get('upload_date', ''),
                    'thumbnail': info.get('thumbnail', ''),
                    'formats': info.get('formats', [])
                }
        except Exception as e:
            return {'error': str(e)}

# ==================== CUSTOM WIDGETS ====================
class RoundedButton(ButtonBehavior, BoxLayout):
    """Custom rounded button"""
    text = StringProperty('')
    icon = StringProperty('')
    bg_color = ListProperty([0.2, 0.5, 0.8, 1])
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (1, None)
        self.height = dp(50)
        self.padding = [dp(15), dp(10)]
        self.spacing = dp(10)
        self.orientation = 'horizontal'
        
        # Add icon if exists
        if self.icon:
            icon_img = Image(source=self.icon, size_hint=(None, None), 
                           size=(dp(24), dp(24)))
            self.add_widget(icon_img)
        
        # Add text
        text_label = Label(text=self.text, color=(1, 1, 1, 1),
                         font_size=sp(16), bold=True,
                         halign='left', valign='middle')
        text_label.bind(size=text_label.setter('text_size'))
        self.add_widget(text_label)
        
        # Rounded background
        with self.canvas.before:
            self.bg_color_obj = Color(*self.bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, 
                                       radius=[dp(10)])
        
        self.bind(pos=self._update_rect, size=self._update_rect)
    
    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size

class DownloadCard(BoxLayout):
    """Download display card"""
    title = StringProperty('')
    status = StringProperty('Pending')
    progress = NumericProperty(0)
    speed = StringProperty('0 KB/s')
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.size_hint_y = None
        self.height = dp(100)
        self.padding = [dp(10), dp(10)]
        self.spacing = dp(5)
        
        # Card background
        with self.canvas.before:
            Color(0.95, 0.95, 0.95, 1)
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, 
                                          radius=[dp(8)])
        
        # Title row
        title_layout = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(5))
        self.title_label = Label(text=self.title, color=(0.1, 0.1, 0.1, 1),
                               font_size=sp(14), bold=True, halign='left',
                               size_hint_x=0.7)
        self.title_label.bind(size=self.title_label.setter('text_size'))
        
        self.status_label = Label(text=self.status, color=(0.5, 0.5, 0.5, 1),
                                font_size=sp(12), size_hint_x=0.3,
                                halign='right')
        self.status_label.bind(size=self.status_label.setter('text_size'))
        
        title_layout.add_widget(self.title_label)
        title_layout.add_widget(self.status_label)
        
        # Progress bar
        self.progress_bar = ProgressBar(max=100, value=self.progress,
                                      size_hint_y=None, height=dp(20))
        
        # Details row
        details_layout = BoxLayout(size_hint_y=None, height=dp(20))
        self.progress_text = Label(text=f'{self.progress}%', 
                                 color=(0.3, 0.3, 0.3, 1),
                                 font_size=sp(12), size_hint_x=0.5)
        
        self.speed_label = Label(text=self.speed, color=(0.3, 0.3, 0.3, 1),
                               font_size=sp(12), size_hint_x=0.5,
                               halign='right')
        self.speed_label.bind(size=self.speed_label.setter('text_size'))
        
        details_layout.add_widget(self.progress_text)
        details_layout.add_widget(self.speed_label)
        
        # Add all elements
        self.add_widget(title_layout)
        self.add_widget(self.progress_bar)
        self.add_widget(details_layout)
        
        # Bind properties to updates
        self.bind(pos=self._update_bg, size=self._update_bg)
        self.bind(progress=self._update_progress)
        self.bind(status=self._update_status)
        self.bind(speed=self._update_speed)
    
    def _update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
    
    def _update_progress(self, instance, value):
        self.progress_bar.value = value
        self.progress_text.text = f'{int(value)}%'
        
        # Change color based on progress
        if value >= 100:
            self.status_label.color = (0, 0.6, 0, 1)
        elif value > 0:
            self.status_label.color = (0.2, 0.4, 0.8, 1)
    
    def _update_status(self, instance, value):
        self.status_label.text = value
    
    def _update_speed(self, instance, value):
        self.speed_label.text = value

# ==================== SCREENS ====================
class HomeScreen(Screen):
    """Home screen"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'home'
        
        # Main layout
        main_layout = FloatLayout()
        
        # Background
        with main_layout.canvas.before:
            Color(0.1, 0.1, 0.2, 1)
            Rectangle(pos=main_layout.pos, size=Window.size)
        
        # Main title
        title_layout = BoxLayout(orientation='vertical', 
                               size_hint=(0.9, 0.25),
                               pos_hint={'center_x': 0.5, 'top': 0.95},
                               spacing=dp(5))
        
        logo_label = Label(text='🎬', font_size=sp(50))
        title_label = Label(text='YouTube Downloader Pro', 
                          font_size=sp(24), color=(1, 1, 1, 1),
                          bold=True)
        subtitle_label = Label(text='Fast & High Quality Downloads', 
                             font_size=sp(16), color=(0.8, 0.8, 1, 1))
        creator_label = Label(text='Made by: YST', 
                           font_size=sp(14), color=(0.7, 0.7, 0.9, 1))
        
        title_layout.add_widget(logo_label)
        title_layout.add_widget(title_label)
        title_layout.add_widget(subtitle_label)
        title_layout.add_widget(creator_label)
        
        # Statistics
        stats = db.get_statistics()
        stats_layout = GridLayout(cols=2, rows=2,
                                size_hint=(0.9, 0.2),
                                pos_hint={'center_x': 0.5, 'center_y': 0.65},
                                spacing=dp(10), padding=dp(10))
        
        stats_layout.add_widget(self._create_stat_box('Total Downloads', 
                                                     str(stats['total_downloads'])))
        stats_layout.add_widget(self._create_stat_box('Total Size', 
                                                     DownloadManager().format_size(stats['total_size'])))
        
        if stats['last_download']:
            last_title = stats['last_download'][0][:20] + '...' if len(stats['last_download'][0]) > 20 else stats['last_download'][0]
            last_date = stats['last_download'][1].split()[0] if stats['last_download'][1] else 'N/A'
            stats_layout.add_widget(self._create_stat_box('Last Download', last_title))
            stats_layout.add_widget(self._create_stat_box('Date', last_date))
        
        # Buttons
        buttons_layout = BoxLayout(orientation='vertical',
                                 size_hint=(0.9, 0.4),
                                 pos_hint={'center_x': 0.5, 'center_y': 0.35},
                                 spacing=dp(15))
        
        buttons = [
            ('📥 Download Video', [0.2, 0.6, 0.9, 1], 'download'),
            ('🎵 Extract Audio', [0.3, 0.7, 0.5, 1], 'audio'),
            ('📜 History', [0.8, 0.5, 0.2, 1], 'history'),
            ('⚙️ Settings', [0.6, 0.3, 0.8, 1], 'settings')
        ]
        
        for text, color, screen in buttons:
            btn = RoundedButton(text=text, bg_color=color)
            btn.bind(on_release=lambda x, s=screen: self.go_to_screen(s))
            buttons_layout.add_widget(btn)
        
        # Footer
        footer = Label(text='© 2024 YouTube Downloader Pro - All Rights Reserved',
                     font_size=sp(12), color=(0.7, 0.7, 0.7, 1),
                     size_hint=(1, None), height=dp(30),
                     pos_hint={'center_x': 0.5, 'y': 0.02})
        
        # Add all widgets
        main_layout.add_widget(title_layout)
        main_layout.add_widget(stats_layout)
        main_layout.add_widget(buttons_layout)
        main_layout.add_widget(footer)
        
        self.add_widget(main_layout)
    
    def _create_stat_box(self, label, value):
        """Create statistics box"""
        box = BoxLayout(orientation='vertical', padding=dp(5))
        with box.canvas.before:
            Color(0.2, 0.2, 0.3, 0.8)
            RoundedRectangle(pos=box.pos, size=box.size, radius=[dp(5)])
        
        label_widget = Label(text=label, font_size=sp(12), 
                           color=(0.8, 0.8, 1, 1))
        value_widget = Label(text=value, font_size=sp(16), 
                           color=(1, 1, 1, 1), bold=True)
        
        box.add_widget(label_widget)
        box.add_widget(value_widget)
        return box
    
    def go_to_screen(self, screen_name):
        """Navigate to another screen"""
        self.manager.current = screen_name

class DownloadScreen(Screen):
    """Download screen"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'download'
        self.download_manager = DownloadManager()
        self.current_downloads = []
        
        # Main layout
        layout = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(15))
        
        # Header
        header = self._create_header('Download Video', 'home')
        layout.add_widget(header)
        
        # URL input field
        url_layout = BoxLayout(orientation='vertical', spacing=dp(5), 
                             size_hint_y=None, height=dp(90))
        url_label = Label(text='YouTube URL:', font_size=sp(16), 
                         halign='left', size_hint_y=None, height=dp(30))
        url_label.bind(size=url_label.setter('text_size'))
        
        self.url_input = TextInput(multiline=False, size_hint_y=None, height=dp(40),
                                  hint_text='https://www.youtube.com/watch?v=...',
                                  font_size=sp(14))
        
        url_layout.add_widget(url_label)
        url_layout.add_widget(self.url_input)
        layout.add_widget(url_layout)
        
        # Video info
        self.video_info_layout = BoxLayout(orientation='vertical', 
                                         size_hint_y=None, height=dp(0),
                                         spacing=dp(5))
        layout.add_widget(self.video_info_layout)
        
        # Get info button
        info_btn = Button(text='Get Video Information', 
                         size_hint_y=None, height=dp(40),
                         background_color=(0.3, 0.5, 0.7, 1),
                         color=(1, 1, 1, 1))
        info_btn.bind(on_release=self.get_video_info)
        layout.add_widget(info_btn)
        
        # Quality selection
        quality_layout = BoxLayout(orientation='vertical', spacing=dp(5),
                                 size_hint_y=None, height=dp(80))
        quality_label = Label(text='Video Quality:', font_size=sp(16),
                            halign='left', size_hint_y=None, height=dp(30))
        quality_label.bind(size=quality_label.setter('text_size'))
        
        self.quality_spinner = Spinner(text='1080p',
                                      values=('2160p', '1440p', '1080p', '720p', '480p', '360p', 'Best'),
                                      size_hint_y=None, height=dp(40))
        
        quality_layout.add_widget(quality_label)
        quality_layout.add_widget(self.quality_spinner)
        layout.add_widget(quality_layout)
        
        # Format selection
        format_layout = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        format_label = Label(text='Format:', font_size=sp(16),
                           size_hint_x=0.3)
        
        format_buttons = BoxLayout(spacing=dp(5))
        self.mp4_btn = ToggleButton(text='MP4', group='format', state='down')
        self.webm_btn = ToggleButton(text='WEBM', group='format')
        self.mkv_btn = ToggleButton(text='MKV', group='format')
        
        format_buttons.add_widget(self.mp4_btn)
        format_buttons.add_widget(self.webm_btn)
        format_buttons.add_widget(self.mkv_btn)
        
        format_layout.add_widget(format_label)
        format_layout.add_widget(format_buttons)
        layout.add_widget(format_layout)
        
        # Download button
        download_btn = Button(text='START DOWNLOAD', size_hint_y=None, height=dp(50),
                            background_color=(0.2, 0.6, 0.2, 1),
                            color=(1, 1, 1, 1), font_size=sp(18), bold=True)
        download_btn.bind(on_release=self.start_download)
        layout.add_widget(download_btn)
        
        # Active downloads
        active_label = Label(text='Active Downloads:', font_size=sp(16), bold=True,
                           size_hint_y=None, height=dp(30))
        layout.add_widget(active_label)
        
        self.downloads_scroll = ScrollView(size_hint=(1, 0.4))
        self.downloads_container = BoxLayout(orientation='vertical', spacing=dp(10),
                                           size_hint_y=None)
        self.downloads_container.bind(minimum_height=self.downloads_container.setter('height'))
        self.downloads_scroll.add_widget(self.downloads_container)
        layout.add_widget(self.downloads_scroll)
        
        self.add_widget(layout)
    
    def _create_header(self, title, back_screen):
        """Create screen header"""
        header = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        
        back_btn = Button(text='← Back', size_hint_x=None, width=dp(80),
                         font_size=sp(14))
        back_btn.bind(on_release=lambda x: setattr(self.manager, 'current', back_screen))
        
        title_label = Label(text=title, font_size=sp(20), bold=True,
                          halign='center')
        title_label.bind(size=title_label.setter('text_size'))
        
        header.add_widget(back_btn)
        header.add_widget(title_label)
        
        return header
    
    def get_video_info(self, instance):
        """Get video information"""
        url = self.url_input.text.strip()
        if not url:
            self.show_message('Error', 'Please enter a YouTube URL')
            return
        
        # Clear previous info
        self.video_info_layout.clear_widgets()
        self.video_info_layout.height = 0
        
        # Show loading
        loading = Label(text='Fetching video information...', 
                       color=(0.5, 0.5, 0.5, 1))
        self.video_info_layout.add_widget(loading)
        self.video_info_layout.height = dp(30)
        
        # Fetch info in separate thread
        thread = threading.Thread(target=self._fetch_video_info, args=(url,))
        thread.daemon = True
        thread.start()
    
    def _fetch_video_info(self, url):
        """Fetch video info in separate thread"""
        info = DownloadManager().get_video_info(url)
        
        def update_ui():
            self.video_info_layout.clear_widgets()
            
            if 'error' in info:
                error_label = Label(text=f'Error: {info["error"]}', 
                                  color=(1, 0.3, 0.3, 1))
                self.video_info_layout.add_widget(error_label)
                self.video_info_layout.height = dp(30)
                return
            
            # Show video info
            info_box = BoxLayout(orientation='vertical', spacing=dp(5),
                               size_hint_y=None)
            
            title = Label(text=f'Title: {info["title"][:50]}...', 
                         color=(0.2, 0.2, 0.2, 1), font_size=sp(14),
                         halign='left')
            title.bind(size=title.setter('text_size'))
            
            duration = f'Duration: {info["duration"] // 60}:{info["duration"] % 60:02d}' if info['duration'] else 'Duration: Unknown'
            duration_label = Label(text=duration, color=(0.4, 0.4, 0.4, 1),
                                 font_size=sp(12))
            
            views = f'Views: {info["view_count"]:,}' if info['view_count'] else 'Views: Unknown'
            views_label = Label(text=views, color=(0.4, 0.4, 0.4, 1),
                              font_size=sp(12))
            
            info_box.add_widget(title)
            info_box.add_widget(duration_label)
            info_box.add_widget(views_label)
            
            self.video_info_layout.add_widget(info_box)
            self.video_info_layout.height = dp(90)
        
        Clock.schedule_once(lambda dt: update_ui())
    
    def start_download(self, instance):
        """Start download"""
        url = self.url_input.text.strip()
        if not url:
            self.show_message('Error', 'Please enter a YouTube URL')
            return
        
        quality = self.quality_spinner.text
        
        # Determine format
        if self.mp4_btn.state == 'down':
            format_type = 'mp4'
        elif self.webm_btn.state == 'down':
            format_type = 'webm'
        else:
            format_type = 'mkv'
        
        # Create download card
        card = DownloadCard(title='Downloading...', status='Preparing')
        self.downloads_container.add_widget(card)
        
        # Start download in separate thread
        thread = threading.Thread(target=self._download_video, 
                                args=(url, quality, format_type, card))
        thread.daemon = True
        thread.start()
    
    def _download_video(self, url, quality, format_type, card):
        """Download video in separate thread"""
        try:
            import yt_dlp
            
            # Update card status
            Clock.schedule_once(lambda dt: setattr(card, 'status', 'Downloading'))
            
            # Setup yt-dlp options
            download_path = db.get_setting('download_path')
            os.makedirs(download_path, exist_ok=True)
            
            ydl_opts = {
                'format': self._get_format_string(quality),
                'outtmpl': os.path.join(download_path, '%(title)s.%(ext)s'),
                'merge_output_format': format_type,
                'progress_hooks': [lambda d: self._progress_hook(d, card)],
                'quiet': True,
                'no_warnings': True,
            }
            
            # Download
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                file_path = ydl.prepare_filename(info)
                
                # Add to database
                file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
                db.add_download(url, info.get('title', 'Unknown'), 
                              file_path, quality, format_type, file_size)
                
                Clock.schedule_once(lambda dt: setattr(card, 'status', 'Completed'))
                Clock.schedule_once(lambda dt: setattr(card, 'progress', 100))
                Clock.schedule_once(lambda dt: self.show_message('Success', 'Download completed!'))
                
        except Exception as e:
            Clock.schedule_once(lambda dt: setattr(card, 'status', f'Error: {str(e)[:30]}'))
            Clock.schedule_once(lambda dt: self.show_message('Error', f'Download failed: {str(e)}'))
    
    def _get_format_string(self, quality):
        """Convert quality to yt-dlp format"""
        quality_map = {
            '2160p': 'bestvideo[height<=2160]+bestaudio/best[height<=2160]',
            '1440p': 'bestvideo[height<=1440]+bestaudio/best[height<=1440]',
            '1080p': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]',
            '720p': 'bestvideo[height<=720]+bestaudio/best[height<=720]',
            '480p': 'bestvideo[height<=480]+bestaudio/best[height<=480]',
            '360p': 'bestvideo[height<=360]+bestaudio/best[height<=360]',
            'Best': 'best'
        }
        return quality_map.get(quality, 'best')
    
    def _progress_hook(self, d, card):
        """Download progress handler"""
        if d['status'] == 'downloading':
            if 'total_bytes' in d and d['total_bytes']:
                progress = (d['downloaded_bytes'] / d['total_bytes']) * 100
                speed = d.get('speed', 0)
                
                if speed > 0:
                    speed_text = DownloadManager().format_size(speed) + '/s'
                else:
                    speed_text = '...'
                
                Clock.schedule_once(lambda dt: setattr(card, 'progress', progress))
                Clock.schedule_once(lambda dt: setattr(card, 'speed', speed_text))
                
                if 'fragment_index' in d:
                    Clock.schedule_once(lambda dt: setattr(card, 'status', 
                                                         f'Part {d["fragment_index"]} of {d.get("fragment_count", "?")}'))
    
    def show_message(self, title, message):
        """Show message popup"""
        content = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(10))
        content.add_widget(Label(text=message, font_size=sp(14)))
        
        close_btn = Button(text='OK', size_hint_y=None, height=dp(40))
        
        popup = Popup(title=title, content=content, 
                     size_hint=(0.8, 0.4))
        close_btn.bind(on_release=popup.dismiss)
        
        content.add_widget(close_btn)
        popup.open()

class AudioScreen(Screen):
    """Audio extraction screen"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'audio'
        
        layout = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(15))
        
        # Header
        header = BoxLayout(size_hint_y=None, height=dp(50))
        back_btn = Button(text='← Back', size_hint_x=None, width=dp(80),
                         font_size=sp(14))
        back_btn.bind(on_release=lambda x: setattr(self.manager, 'current', 'home'))
        
        title = Label(text='Extract Audio', font_size=sp(20), bold=True,
                     halign='center')
        title.bind(size=title.setter('text_size'))
        
        header.add_widget(back_btn)
        header.add_widget(title)
        layout.add_widget(header)
        
        # Video URL
        url_label = Label(text='Video URL:', font_size=sp(16),
                         halign='left', size_hint_y=None, height=dp(30))
        url_label.bind(size=url_label.setter('text_size'))
        
        self.url_input = TextInput(multiline=False, size_hint_y=None, height=dp(40),
                                  hint_text='https://www.youtube.com/watch?v=...',
                                  font_size=sp(14))
        
        layout.add_widget(url_label)
        layout.add_widget(self.url_input)
        
        # Audio quality
        quality_layout = BoxLayout(orientation='vertical', spacing=dp(5),
                                 size_hint_y=None, height=dp(80))
        quality_label = Label(text='Audio Quality:', font_size=sp(16),
                            halign='left', size_hint_y=None, height=dp(30))
        quality_label.bind(size=quality_label.setter('text_size'))
        
        self.quality_slider = Slider(min=64, max=320, value=192, step=32)
        self.quality_value = Label(text='192 kbps', font_size=sp(14))
        self.quality_slider.bind(value=self._update_quality)
        
        quality_layout.add_widget(quality_label)
        quality_layout.add_widget(self.quality_slider)
        quality_layout.add_widget(self.quality_value)
        layout.add_widget(quality_layout)
        
        # Audio format
        format_layout = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        format_label = Label(text='Format:', font_size=sp(16),
                           size_hint_x=0.3)
        
        format_buttons = BoxLayout(spacing=dp(5))
        self.mp3_btn = ToggleButton(text='MP3', group='audio_format', state='down')
        self.m4a_btn = ToggleButton(text='M4A', group='audio_format')
        self.ogg_btn = ToggleButton(text='OGG', group='audio_format')
        
        format_buttons.add_widget(self.mp3_btn)
        format_buttons.add_widget(self.m4a_btn)
        format_buttons.add_widget(self.ogg_btn)
        
        format_layout.add_widget(format_label)
        format_layout.add_widget(format_buttons)
        layout.add_widget(format_layout)
        
        # Extract button
        extract_btn = Button(text='EXTRACT AUDIO', size_hint_y=None, height=dp(50),
                           background_color=(0.3, 0.7, 0.5, 1),
                           color=(1, 1, 1, 1), font_size=sp(18), bold=True)
        extract_btn.bind(on_release=self.extract_audio)
        layout.add_widget(extract_btn)
        
        self.add_widget(layout)
    
    def _update_quality(self, instance, value):
        """Update audio quality value"""
        self.quality_value.text = f'{int(value)} kbps'
    
    def extract_audio(self, instance):
        """Extract audio from video"""
        url = self.url_input.text.strip()
        if not url:
            self.show_message('Error', 'Please enter a video URL')
            return
        
        # Determine format
        if self.mp3_btn.state == 'down':
            format_type = 'mp3'
        elif self.m4a_btn.state == 'down':
            format_type = 'm4a'
        else:
            format_type = 'ogg'
        
        bitrate = int(self.quality_slider.value)
        
        self.show_message('Under Development', 
                         f'Audio extraction feature under development\n'
                         f'Format: {format_type}\n'
                         f'Quality: {bitrate} kbps')
    
    def show_message(self, title, message):
        """Show message popup"""
        content = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(10))
        content.add_widget(Label(text=message, font_size=sp(14)))
        
        close_btn = Button(text='OK', size_hint_y=None, height=dp(40))
        
        popup = Popup(title=title, content=content, 
                     size_hint=(0.8, 0.4))
        close_btn.bind(on_release=popup.dismiss)
        
        content.add_widget(close_btn)
        popup.open()

class HistoryScreen(Screen):
    """Download history screen"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'history'
        
        layout = BoxLayout(orientation='vertical', padding=dp(15))
        
        # Header
        header = BoxLayout(size_hint_y=None, height=dp(50))
        back_btn = Button(text='← Back', size_hint_x=None, width=dp(80),
                         font_size=sp(14))
        back_btn.bind(on_release=lambda x: setattr(self.manager, 'current', 'home'))
        
        title = Label(text='Download History', font_size=sp(20), bold=True,
                     halign='center')
        title.bind(size=title.setter('text_size'))
        
        header.add_widget(back_btn)
        header.add_widget(title)
        layout.add_widget(header)
        
        # Download history
        self.history_scroll = ScrollView(size_hint=(1, 0.9))
        self.history_container = BoxLayout(orientation='vertical', spacing=dp(10),
                                         size_hint_y=None)
        self.history_container.bind(minimum_height=self.history_container.setter('height'))
        self.history_scroll.add_widget(self.history_container)
        layout.add_widget(self.history_scroll)
        
        self.add_widget(layout)
        
        # Load history when screen opens
        Clock.schedule_once(lambda dt: self.load_history())
    
    def load_history(self):
        """Load download history"""
        self.history_container.clear_widgets()
        
        downloads = db.get_downloads(limit=20)
        
        if not downloads:
            no_data = Label(text='No previous downloads', 
                          color=(0.5, 0.5, 0.5, 1),
                          font_size=sp(16))
            self.history_container.add_widget(no_data)
            return
        
        for download in downloads:
            card = self._create_download_card(download)
            self.history_container.add_widget(card)
    
    def _create_download_card(self, download):
        """Create card to display download"""
        card = BoxLayout(orientation='vertical', size_hint_y=None, 
                       height=dp(100), padding=dp(10), spacing=dp(5))
        
        # Card background
        with card.canvas.before:
            Color(0.95, 0.95, 0.95, 1)
            RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(8)])
        
        # Title
        id, url, title, file_path, quality, format_type, file_size, date, status = download
        
        title_text = title[:40] + '...' if len(title) > 40 else title
        title_label = Label(text=title_text, color=(0.1, 0.1, 0.1, 1),
                          font_size=sp(14), bold=True, halign='left')
        title_label.bind(size=title_label.setter('text_size'))
        
        # Details
        details = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(5))
        
        left_details = BoxLayout(orientation='vertical', spacing=dp(2))
        left_details.add_widget(Label(text=f'Quality: {quality}', 
                                    color=(0.4, 0.4, 0.4, 1),
                                    font_size=sp(12), halign='left'))
        left_details.add_widget(Label(text=f'Format: {format_type}', 
                                    color=(0.4, 0.4, 0.4, 1),
                                    font_size=sp(12), halign='left'))
        
        right_details = BoxLayout(orientation='vertical', spacing=dp(2))
        right_details.add_widget(Label(text=f'Size: {DownloadManager().format_size(file_size)}', 
                                     color=(0.4, 0.4, 0.4, 1),
                                     font_size=sp(12), halign='left'))
        
        # Convert date
        try:
            date_obj = datetime.strptime(date, '%Y-%m-%d %H:%M:%S')
            date_str = date_obj.strftime('%Y/%m/%d %H:%M')
        except:
            date_str = date
        
        right_details.add_widget(Label(text=f'Date: {date_str}', 
                                     color=(0.4, 0.4, 0.4, 1),
                                     font_size=sp(12), halign='left'))
        
        details.add_widget(left_details)
        details.add_widget(right_details)
        
        card.add_widget(title_label)
        card.add_widget(details)
        
        return card

class SettingsScreen(Screen):
    """Settings screen"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'settings'
        
        layout = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(15))
        
        # Header
        header = BoxLayout(size_hint_y=None, height=dp(50))
        back_btn = Button(text='← Back', size_hint_x=None, width=dp(80),
                         font_size=sp(14))
        back_btn.bind(on_release=lambda x: setattr(self.manager, 'current', 'home'))
        
        title = Label(text='Settings', font_size=sp(20), bold=True,
                     halign='center')
        title.bind(size=title.setter('text_size'))
        
        header.add_widget(back_btn)
        header.add_widget(title)
        layout.add_widget(header)
        
        # Download path
        path_layout = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(10))
        path_label = Label(text='Download Path:', font_size=sp(16),
                          size_hint_x=0.4)
        path_label.bind(size=path_label.setter('text_size'))
        
        self.path_input = TextInput(text=db.get_setting('download_path'),
                                   multiline=False, size_hint_x=0.6,
                                   font_size=sp(14))
        
        path_layout.add_widget(path_label)
        path_layout.add_widget(self.path_input)
        layout.add_widget(path_layout)
        
        # Default quality
        quality_layout = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        quality_label = Label(text='Default Quality:', font_size=sp(16),
                            size_hint_x=0.4)
        
        self.quality_spinner = Spinner(text=db.get_setting('default_quality'),
                                      values=('2160p', '1440p', '1080p', '720p', '480p', '360p'),
                                      size_hint_x=0.6)
        
        quality_layout.add_widget(quality_label)
        quality_layout.add_widget(self.quality_spinner)
        layout.add_widget(quality_layout)
        
        # Default format
        format_layout = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        format_label = Label(text='Default Format:', font_size=sp(16),
                           size_hint_x=0.4)
        
        format_buttons = BoxLayout(spacing=dp(5))
        self.default_mp4 = ToggleButton(text='MP4', group='default_format')
        self.default_webm = ToggleButton(text='WEBM', group='default_format')
        
        default_format = db.get_setting('default_format', 'mp4')
        if default_format == 'mp4':
            self.default_mp4.state = 'down'
        else:
            self.default_webm.state = 'down'
        
        format_buttons.add_widget(self.default_mp4)
        format_buttons.add_widget(self.default_webm)
        
        format_layout.add_widget(format_label)
        format_layout.add_widget(format_buttons)
        layout.add_widget(format_layout)
        
        # Concurrent downloads
        concurrent_layout = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(10))
        concurrent_label = Label(text='Concurrent Downloads:', font_size=sp(16),
                               size_hint_x=0.4)
        
        self.concurrent_slider = Slider(min=1, max=5, 
                                       value=int(db.get_setting('max_concurrent_downloads', '3')))
        self.concurrent_value = Label(text=f'{int(self.concurrent_slider.value)}')
        self.concurrent_slider.bind(value=lambda s, v: setattr(self.concurrent_value, 'text', str(int(v))))
        
        concurrent_layout.add_widget(concurrent_label)
        concurrent_layout.add_widget(self.concurrent_slider)
        concurrent_layout.add_widget(self.concurrent_value)
        layout.add_widget(concurrent_layout)
        
        # Save button
        save_btn = Button(text='SAVE SETTINGS', size_hint_y=None, height=dp(50),
                         background_color=(0.2, 0.6, 0.9, 1),
                         color=(1, 1, 1, 1), font_size=sp(18), bold=True)
        save_btn.bind(on_release=self.save_settings)
        layout.add_widget(save_btn)
        
        # App info
        info_box = BoxLayout(orientation='vertical', spacing=dp(5),
                           size_hint_y=None, height=dp(100))
        
        app_name = Label(text='YouTube Downloader Pro v1.0', 
                       font_size=sp(16), bold=True, color=(0.4, 0.4, 0.4, 1))
        
        creator = Label(text='Made by: YST', 
                      font_size=sp(14), color=(0.5, 0.5, 0.5, 1))
        
        copyright = Label(text='© 2024 - All Rights Reserved', 
                         font_size=sp(12), color=(0.6, 0.6, 0.6, 1))
        
        info_box.add_widget(app_name)
        info_box.add_widget(creator)
        info_box.add_widget(copyright)
        layout.add_widget(info_box)
        
        self.add_widget(layout)
    
    def save_settings(self, instance):
        """Save settings"""
        # Download path
        db.update_setting('download_path', self.path_input.text)
        
        # Default quality
        db.update_setting('default_quality', self.quality_spinner.text)
        
        # Default format
        default_format = 'mp4' if self.default_mp4.state == 'down' else 'webm'
        db.update_setting('default_format', default_format)
        
        # Concurrent downloads
        db.update_setting('max_concurrent_downloads', str(int(self.concurrent_slider.value)))
        
        self.show_message('Success', 'Settings saved successfully')
    
    def show_message(self, title, message):
        """Show message popup"""
        content = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(10))
        content.add_widget(Label(text=message, font_size=sp(14)))
        
        close_btn = Button(text='OK', size_hint_y=None, height=dp(40))
        
        popup = Popup(title=title, content=content, 
                     size_hint=(0.8, 0.4))
        close_btn.bind(on_release=popup.dismiss)
        
        content.add_widget(close_btn)
        popup.open()

# ==================== MAIN APPLICATION ====================
class YouTubeDownloaderPro(App):
    """Main application"""
    def build(self):
        self.title = 'YouTube Downloader Pro'
        self.icon = 'icon.png' if os.path.exists('icon.png') else None
        
        # Screen manager
        sm = ScreenManager()
        
        # Add screens
        sm.add_widget(HomeScreen())
        sm.add_widget(DownloadScreen())
        sm.add_widget(AudioScreen())
        sm.add_widget(HistoryScreen())
        sm.add_widget(SettingsScreen())
        
        return sm
    
    def on_start(self):
        """When app starts"""
        print("=" * 50)
        print("🎬 YouTube Downloader Pro - Started")
        print(f"📱 Screen size: {Window.size}")
        print(f"💾 Database: {db.db_path}")
        print(f"📂 Download path: {db.get_setting('download_path')}")
        print("=" * 50)
        
        # Check required libraries
        try:
            import yt_dlp
            print("✅ yt-dlp is available")
        except ImportError:
            print("❌ yt-dlp is NOT installed")
            print("💡 Install with: pip install yt-dlp")
    
    def on_stop(self):
        """When app stops"""
        print("👋 YouTube Downloader Pro - Stopped")

# ==================== RUN APPLICATION ====================
if __name__ == '__main__':
    # Create necessary folders
    os.makedirs('downloads', exist_ok=True)
    
    # Run the app
    YouTubeDownloaderPro().run()
