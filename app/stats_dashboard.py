from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout
from PyQt6.QtCore import QTimer, Qt
import pyqtgraph as pg
import numpy as np
try:
    from app import db_handler
except ImportError:
    import db_handler

class StatsDashboard(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Live Statistics Dashboard")
        self.resize(1000, 700)
        self.setStyleSheet("background-color: #121212; color: #FFFFFF;")
        
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        
        # -----------------------------------------------------
        # STAT CARDS
        # -----------------------------------------------------
        cards_layout = QHBoxLayout()
        self.cards = {
            "Total": QLabel("0"),
            "Accepted": QLabel("0"),
            "Rejected": QLabel("0"),
            "Rate": QLabel("0.0%")
        }
        
        for title, label in self.cards.items():
            card = QWidget()
            card.setStyleSheet("background-color: #1E1E1E; border-radius: 8px;")
            clayout = QVBoxLayout(card)
            
            t_lbl = QLabel(title)
            t_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t_lbl.setStyleSheet("color: #B0BEC5; font-size: 14px; font-weight: bold;")
            
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("color: #4DB8FF; font-size: 24px; font-weight: bold;")
            
            clayout.addWidget(t_lbl)
            clayout.addWidget(label)
            cards_layout.addWidget(card)
            
        layout.addLayout(cards_layout)
        
        # -----------------------------------------------------
        # CHARTS GRID
        # -----------------------------------------------------
        charts_layout = QGridLayout()
        
        # CHART 1: Rate over time
        self.plot_rate = pg.PlotWidget(title="Acceptance Rate (%) - Last 60 Mins")
        self.plot_rate.setBackground('#1A1A1A')
        self.plot_rate.showGrid(x=True, y=True, alpha=0.3)
        self.plot_rate.setYRange(0, 105)
        self.rate_curve = self.plot_rate.plot(pen=pg.mkPen(color='#00E676', width=3))
        charts_layout.addWidget(self.plot_rate, 0, 0, 1, 2)
        
        # CHART 2: Reject Reasons
        self.plot_reasons = pg.PlotWidget(title="Reject Reasons (Today)")
        self.plot_reasons.setBackground('#1A1A1A')
        self.plot_reasons.showGrid(x=True, y=True, alpha=0.3)
        charts_layout.addWidget(self.plot_reasons, 1, 0)
        
        # CHART 3: Batch Comparison
        self.plot_batches = pg.PlotWidget(title="Batch Accuracy (Today)")
        self.plot_batches.setBackground('#1A1A1A')
        self.plot_batches.showGrid(x=True, y=True, alpha=0.3)
        charts_layout.addWidget(self.plot_batches, 1, 1)
        
        layout.addLayout(charts_layout)
        
        # Auto-refresh timer (10 seconds)
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_stats)
        self.timer.start(10000)
        self.refresh_stats()
        
    def refresh_stats(self):
        # Update Cards
        try:
            stats = db_handler.get_stats()
            self.cards["Total"].setText(str(stats["total_captured"]))
            self.cards["Accepted"].setText(str(stats["accepted"]))
            self.cards["Rejected"].setText(str(stats["rejected"]))
            self.cards["Rate"].setText(f"{stats['rate']}%")
        except Exception:
            pass
            
        # Update Line Chart (Time vs Rate)
        try:
            timeseries = db_handler.get_stats_timeseries(60)
            if timeseries:
                rates = [x[1] for x in timeseries]
                x_ticks = range(len(rates))
                x_labels = [(i, timeseries[i][0]) for i in range(len(rates)) if i % max(1, len(rates)//5) == 0]
                
                self.plot_rate.getAxis('bottom').setTicks([x_labels])
                self.rate_curve.setData(x_ticks, rates)
        except Exception:
            pass
            
        # Update Reject Reasons Bar Chart
        try:
            self.plot_reasons.clear()
            reasons_data = db_handler.get_reject_reasons_today()
            if reasons_data:
                labels = [r[0][:10] for r in reasons_data]
                counts = [r[1] for r in reasons_data]
                bg = pg.BarGraphItem(x=range(len(counts)), height=counts, width=0.6, brush='#FF5252')
                self.plot_reasons.addItem(bg)
                self.plot_reasons.getAxis('bottom').setTicks([list(enumerate(labels))])
        except Exception:
            pass
            
        # Update Batch Comparison Bar Chart
        try:
            self.plot_batches.clear()
            batch_data = db_handler.get_batch_stats()
            if batch_data:
                labels = [b[0][:10] for b in batch_data]
                accepted = [b[1] for b in batch_data]
                rejected = [b[2] for b in batch_data]
                
                x = np.arange(len(labels))
                bg1 = pg.BarGraphItem(x=x - 0.2, height=accepted, width=0.35, brush='#00E676')
                bg2 = pg.BarGraphItem(x=x + 0.2, height=rejected, width=0.35, brush='#FF5252')
                
                self.plot_batches.addItem(bg1)
                self.plot_batches.addItem(bg2)
                self.plot_batches.getAxis('bottom').setTicks([list(enumerate(labels))])
        except Exception:
            pass
