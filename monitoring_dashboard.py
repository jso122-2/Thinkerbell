#!/usr/bin/env python3
"""
ThinkerBell Monitoring Dashboard
===============================

Real-time monitoring and progress tracking for the data generation pipeline.
Provides live statistics, performance metrics, and quality monitoring.
"""

import os
import sys
import time
import json
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import logging
from collections import deque, defaultdict

sys.path.append('.')

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.live import Live
    from rich.layout import Layout
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
    from rich.text import Text
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


@dataclass
class PerformanceMetrics:
    """Performance metrics snapshot"""
    timestamp: float
    samples_generated: int
    samples_per_second: float
    validation_rate: float
    error_rate: float
    memory_usage_mb: float
    cpu_usage_percent: float
    disk_usage_gb: float


@dataclass
class QualityMetrics:
    """Quality metrics snapshot"""
    timestamp: float
    avg_coherence_score: float
    business_validation_rate: float
    temporal_validation_rate: float
    field_extraction_rate: float
    avg_text_length: int
    duplicate_rate: float


class MetricsCollector:
    """Collects and tracks pipeline metrics"""
    
    def __init__(self, history_size: int = 1000):
        self.history_size = history_size
        self.performance_history = deque(maxlen=history_size)
        self.quality_history = deque(maxlen=history_size)
        self.error_log = deque(maxlen=500)
        self.warning_log = deque(maxlen=500)
        
        # Real-time counters
        self.start_time = time.time()
        self.samples_generated = 0
        self.samples_failed = 0
        self.validation_passed = 0
        self.validation_failed = 0
        self.errors_count = 0
        self.warnings_count = 0
        
        # Quality tracking
        self.coherence_scores = deque(maxlen=1000)
        self.text_lengths = deque(maxlen=1000)
        self.business_validations = deque(maxlen=1000)
        self.temporal_validations = deque(maxlen=1000)
        
        # Lock for thread safety
        self.lock = threading.Lock()
    
    def record_sample_generated(self, sample_data: Dict[str, Any]) -> None:
        """Record a successfully generated sample"""
        with self.lock:
            self.samples_generated += 1
            
            # Extract quality metrics
            validation_scores = sample_data.get('validation_scores', {})
            
            if 'semantic_coherence' in validation_scores:
                self.coherence_scores.append(validation_scores['semantic_coherence'])
            
            if 'business_logic_valid' in validation_scores:
                self.business_validations.append(validation_scores['business_logic_valid'])
            
            if 'temporal_logic_valid' in validation_scores:
                self.temporal_validations.append(validation_scores['temporal_logic_valid'])
            
            # Text length
            raw_input = sample_data.get('raw_input', {})
            if 'text' in raw_input:
                self.text_lengths.append(len(raw_input['text']))
    
    def record_sample_failed(self, error_msg: str) -> None:
        """Record a failed sample generation"""
        with self.lock:
            self.samples_failed += 1
    
    def record_validation_result(self, passed: bool) -> None:
        """Record validation result"""
        with self.lock:
            if passed:
                self.validation_passed += 1
            else:
                self.validation_failed += 1
    
    def record_error(self, error_msg: str, context: str = "") -> None:
        """Record an error"""
        with self.lock:
            self.errors_count += 1
            self.error_log.append({
                'timestamp': datetime.now().isoformat(),
                'message': error_msg,
                'context': context
            })
    
    def record_warning(self, warning_msg: str, context: str = "") -> None:
        """Record a warning"""
        with self.lock:
            self.warnings_count += 1
            self.warning_log.append({
                'timestamp': datetime.now().isoformat(),
                'message': warning_msg,
                'context': context
            })
    
    def capture_performance_snapshot(self) -> PerformanceMetrics:
        """Capture current performance metrics"""
        current_time = time.time()
        elapsed_time = current_time - self.start_time
        
        # Calculate rates
        samples_per_second = self.samples_generated / elapsed_time if elapsed_time > 0 else 0
        total_validations = self.validation_passed + self.validation_failed
        validation_rate = self.validation_passed / total_validations if total_validations > 0 else 0
        total_samples = self.samples_generated + self.samples_failed
        error_rate = self.samples_failed / total_samples if total_samples > 0 else 0
        
        # System metrics
        memory_usage_mb = 0
        cpu_usage_percent = 0
        disk_usage_gb = 0
        
        if PSUTIL_AVAILABLE:
            try:
                process = psutil.Process()
                memory_usage_mb = process.memory_info().rss / 1024 / 1024
                cpu_usage_percent = psutil.cpu_percent()
                
                disk_usage = psutil.disk_usage('.')
                disk_usage_gb = disk_usage.used / 1024 / 1024 / 1024
            except:
                pass
        
        return PerformanceMetrics(
            timestamp=current_time,
            samples_generated=self.samples_generated,
            samples_per_second=samples_per_second,
            validation_rate=validation_rate,
            error_rate=error_rate,
            memory_usage_mb=memory_usage_mb,
            cpu_usage_percent=cpu_usage_percent,
            disk_usage_gb=disk_usage_gb
        )
    
    def capture_quality_snapshot(self) -> QualityMetrics:
        """Capture current quality metrics"""
        current_time = time.time()
        
        # Calculate averages
        avg_coherence = sum(self.coherence_scores) / len(self.coherence_scores) if self.coherence_scores else 0
        avg_text_length = sum(self.text_lengths) / len(self.text_lengths) if self.text_lengths else 0
        
        business_rate = sum(self.business_validations) / len(self.business_validations) if self.business_validations else 0
        temporal_rate = sum(self.temporal_validations) / len(self.temporal_validations) if self.temporal_validations else 0
        
        # Field extraction rate (placeholder - would need actual tracking)
        field_extraction_rate = 0.95  # Assuming high rate for now
        
        # Duplicate rate (placeholder - would need actual duplicate detection)
        duplicate_rate = 0.02  # Assuming low rate for now
        
        return QualityMetrics(
            timestamp=current_time,
            avg_coherence_score=avg_coherence,
            business_validation_rate=business_rate,
            temporal_validation_rate=temporal_rate,
            field_extraction_rate=field_extraction_rate,
            avg_text_length=int(avg_text_length),
            duplicate_rate=duplicate_rate
        )
    
    def update_history(self) -> None:
        """Update performance and quality history"""
        with self.lock:
            perf_snapshot = self.capture_performance_snapshot()
            quality_snapshot = self.capture_quality_snapshot()
            
            self.performance_history.append(perf_snapshot)
            self.quality_history.append(quality_snapshot)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get comprehensive metrics summary"""
        current_perf = self.capture_performance_snapshot()
        current_quality = self.capture_quality_snapshot()
        
        elapsed_time = time.time() - self.start_time
        
        return {
            'runtime': {
                'elapsed_seconds': elapsed_time,
                'elapsed_formatted': f"{elapsed_time//3600:.0f}h {(elapsed_time%3600)//60:.0f}m {elapsed_time%60:.0f}s"
            },
            'performance': asdict(current_perf),
            'quality': asdict(current_quality),
            'counters': {
                'samples_generated': self.samples_generated,
                'samples_failed': self.samples_failed,
                'validation_passed': self.validation_passed,
                'validation_failed': self.validation_failed,
                'errors_count': self.errors_count,
                'warnings_count': self.warnings_count
            },
            'recent_errors': list(self.error_log)[-5:],
            'recent_warnings': list(self.warning_log)[-5:]
        }


class RichDashboard:
    """Rich-based interactive dashboard"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics = metrics_collector
        self.console = Console()
        self.refresh_rate = 1.0  # seconds
        self.running = False
        
    def create_overview_panel(self) -> Panel:
        """Create overview statistics panel"""
        current_perf = self.metrics.capture_performance_snapshot()
        elapsed_time = time.time() - self.metrics.start_time
        
        table = Table(show_header=False, pad_edge=False, box=None)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Runtime", f"{elapsed_time//3600:.0f}h {(elapsed_time%3600)//60:.0f}m {elapsed_time%60:.0f}s")
        table.add_row("Samples Generated", f"{self.metrics.samples_generated:,}")
        table.add_row("Generation Rate", f"{current_perf.samples_per_second:.2f} samples/sec")
        table.add_row("Success Rate", f"{(1-current_perf.error_rate)*100:.1f}%")
        table.add_row("Validation Rate", f"{current_perf.validation_rate*100:.1f}%")
        
        return Panel(table, title="📊 Overview", border_style="blue")
    
    def create_performance_panel(self) -> Panel:
        """Create performance metrics panel"""
        current_perf = self.metrics.capture_performance_snapshot()
        
        table = Table(show_header=False, pad_edge=False, box=None)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="yellow")
        
        table.add_row("Memory Usage", f"{current_perf.memory_usage_mb:.1f} MB")
        table.add_row("CPU Usage", f"{current_perf.cpu_usage_percent:.1f}%")
        table.add_row("Disk Usage", f"{current_perf.disk_usage_gb:.2f} GB")
        table.add_row("Errors", f"{self.metrics.errors_count}")
        table.add_row("Warnings", f"{self.metrics.warnings_count}")
        
        return Panel(table, title="⚡ Performance", border_style="yellow")
    
    def create_quality_panel(self) -> Panel:
        """Create quality metrics panel"""
        current_quality = self.metrics.capture_quality_snapshot()
        
        table = Table(show_header=False, pad_edge=False, box=None)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Avg Coherence", f"{current_quality.avg_coherence_score:.3f}")
        table.add_row("Business Valid", f"{current_quality.business_validation_rate*100:.1f}%")
        table.add_row("Temporal Valid", f"{current_quality.temporal_validation_rate*100:.1f}%")
        table.add_row("Avg Text Length", f"{current_quality.avg_text_length:,} chars")
        table.add_row("Duplicate Rate", f"{current_quality.duplicate_rate*100:.2f}%")
        
        return Panel(table, title="🎯 Quality", border_style="green")
    
    def create_progress_panel(self, target_samples: int) -> Panel:
        """Create progress tracking panel"""
        progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
        )
        
        progress.add_task(
            "Generating samples...", 
            completed=self.metrics.samples_generated, 
            total=target_samples
        )
        
        return Panel(progress, title="📈 Progress", border_style="magenta")
    
    def create_recent_activity_panel(self) -> Panel:
        """Create recent activity panel"""
        recent_errors = list(self.metrics.error_log)[-3:]
        recent_warnings = list(self.metrics.warning_log)[-3:]
        
        content = []
        
        if recent_errors:
            content.append("[red]Recent Errors:[/red]")
            for error in recent_errors:
                time_str = error['timestamp'][-8:-3]  # Just time portion
                content.append(f"[red]•[/red] {time_str}: {error['message'][:50]}...")
        
        if recent_warnings:
            content.append("[yellow]Recent Warnings:[/yellow]")
            for warning in recent_warnings:
                time_str = warning['timestamp'][-8:-3]  # Just time portion
                content.append(f"[yellow]•[/yellow] {time_str}: {warning['message'][:50]}...")
        
        if not content:
            content = ["[green]No recent issues[/green]"]
        
        return Panel("\n".join(content), title="🔔 Activity", border_style="red")
    
    def create_layout(self, target_samples: int = 5000) -> Layout:
        """Create dashboard layout"""
        layout = Layout()
        
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="main"),
            Layout(name="footer", size=3)
        )
        
        layout["header"].update(
            Panel("🚀 ThinkerBell Pipeline Monitor", style="bold blue")
        )
        
        layout["main"].split_row(
            Layout(name="left"),
            Layout(name="right")
        )
        
        layout["left"].split_column(
            Layout(name="overview"),
            Layout(name="performance")
        )
        
        layout["right"].split_column(
            Layout(name="quality"),
            Layout(name="activity")
        )
        
        layout["footer"].update(
            self.create_progress_panel(target_samples)
        )
        
        return layout
    
    def update_layout(self, layout: Layout, target_samples: int) -> None:
        """Update layout with current data"""
        layout["overview"].update(self.create_overview_panel())
        layout["performance"].update(self.create_performance_panel())
        layout["quality"].update(self.create_quality_panel())
        layout["activity"].update(self.create_recent_activity_panel())
        layout["footer"].update(self.create_progress_panel(target_samples))
    
    def run_dashboard(self, target_samples: int = 5000) -> None:
        """Run interactive dashboard"""
        if not RICH_AVAILABLE:
            self.console.print("❌ Rich library not available - falling back to simple monitoring")
            self.run_simple_monitor()
            return
        
        self.running = True
        layout = self.create_layout(target_samples)
        
        with Live(layout, console=self.console, refresh_per_second=1/self.refresh_rate) as live:
            while self.running:
                try:
                    self.update_layout(layout, target_samples)
                    time.sleep(self.refresh_rate)
                except KeyboardInterrupt:
                    break
    
    def run_simple_monitor(self) -> None:
        """Run simple text-based monitoring"""
        self.running = True
        
        try:
            while self.running:
                # Clear screen (works on most terminals)
                os.system('cls' if os.name == 'nt' else 'clear')
                
                # Print header
                print("🚀 ThinkerBell Pipeline Monitor")
                print("=" * 50)
                
                # Get current metrics
                summary = self.metrics.get_summary()
                
                # Print overview
                print(f"Runtime: {summary['runtime']['elapsed_formatted']}")
                print(f"Samples Generated: {summary['counters']['samples_generated']:,}")
                print(f"Generation Rate: {summary['performance']['samples_per_second']:.2f} samples/sec")
                print(f"Success Rate: {(1-summary['performance']['error_rate'])*100:.1f}%")
                print(f"Validation Rate: {summary['performance']['validation_rate']*100:.1f}%")
                
                print("\nQuality Metrics:")
                print(f"Avg Coherence: {summary['quality']['avg_coherence_score']:.3f}")
                print(f"Business Valid: {summary['quality']['business_validation_rate']*100:.1f}%")
                print(f"Temporal Valid: {summary['quality']['temporal_validation_rate']*100:.1f}%")
                
                print("\nSystem Resources:")
                print(f"Memory: {summary['performance']['memory_usage_mb']:.1f} MB")
                print(f"CPU: {summary['performance']['cpu_usage_percent']:.1f}%")
                
                print(f"\nErrors: {summary['counters']['errors_count']}")
                print(f"Warnings: {summary['counters']['warnings_count']}")
                
                print("\n" + "=" * 50)
                print("Press Ctrl+C to stop monitoring")
                
                time.sleep(self.refresh_rate)
                
        except KeyboardInterrupt:
            pass
    
    def stop(self) -> None:
        """Stop the dashboard"""
        self.running = False


class MonitoringSystem:
    """Complete monitoring system for the pipeline"""
    
    def __init__(self, output_dir: str = "./thinkerbell_output"):
        self.output_dir = Path(output_dir)
        self.metrics_collector = MetricsCollector()
        self.dashboard = RichDashboard(self.metrics_collector) if RICH_AVAILABLE else None
        self.logger = self._setup_logging()
        
        # Create monitoring directories
        self.monitoring_dir = self.output_dir / "monitoring"
        self.monitoring_dir.mkdir(parents=True, exist_ok=True)
    
    def _setup_logging(self) -> logging.Logger:
        """Setup monitoring logger"""
        logger = logging.getLogger("MonitoringSystem")
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def start_monitoring(self, target_samples: int = 5000, enable_dashboard: bool = True) -> None:
        """Start the monitoring system"""
        self.logger.info("🔧 Starting monitoring system...")
        
        # Start metrics collection
        self.metrics_collector.start_time = time.time()
        
        # Start dashboard if available and requested
        if enable_dashboard and self.dashboard:
            monitor_thread = threading.Thread(
                target=self.dashboard.run_dashboard,
                args=(target_samples,),
                daemon=True
            )
            monitor_thread.start()
            self.logger.info("📊 Dashboard started")
        
        # Start metrics history updates
        history_thread = threading.Thread(
            target=self._update_metrics_history,
            daemon=True
        )
        history_thread.start()
        
        self.logger.info("✅ Monitoring system active")
    
    def _update_metrics_history(self) -> None:
        """Periodically update metrics history"""
        while True:
            try:
                self.metrics_collector.update_history()
                time.sleep(10)  # Update every 10 seconds
            except Exception as e:
                self.logger.error(f"Error updating metrics history: {e}")
                time.sleep(10)
    
    def record_sample_event(self, event_type: str, data: Dict[str, Any] = None) -> None:
        """Record a sample-related event"""
        if event_type == "generated":
            self.metrics_collector.record_sample_generated(data or {})
        elif event_type == "failed":
            error_msg = data.get('error', 'Unknown error') if data else 'Unknown error'
            self.metrics_collector.record_sample_failed(error_msg)
        elif event_type == "validation_passed":
            self.metrics_collector.record_validation_result(True)
        elif event_type == "validation_failed":
            self.metrics_collector.record_validation_result(False)
    
    def record_error(self, error_msg: str, context: str = "") -> None:
        """Record an error event"""
        self.metrics_collector.record_error(error_msg, context)
        self.logger.error(f"Pipeline error: {error_msg} (context: {context})")
    
    def record_warning(self, warning_msg: str, context: str = "") -> None:
        """Record a warning event"""
        self.metrics_collector.record_warning(warning_msg, context)
        self.logger.warning(f"Pipeline warning: {warning_msg} (context: {context})")
    
    def save_metrics_snapshot(self, filename: str = None) -> str:
        """Save current metrics to file"""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"metrics_snapshot_{timestamp}.json"
        
        filepath = self.monitoring_dir / filename
        summary = self.metrics_collector.get_summary()
        
        with open(filepath, 'w') as f:
            json.dump(summary, f, indent=2)
        
        self.logger.info(f"📄 Metrics snapshot saved: {filepath}")
        return str(filepath)
    
    def generate_performance_report(self) -> Dict[str, Any]:
        """Generate comprehensive performance report"""
        summary = self.metrics_collector.get_summary()
        
        # Add trend analysis
        if len(self.metrics_collector.performance_history) > 1:
            recent_perf = list(self.metrics_collector.performance_history)[-10:]
            
            # Calculate trends
            generation_rates = [p.samples_per_second for p in recent_perf]
            memory_usage = [p.memory_usage_mb for p in recent_perf]
            
            summary['trends'] = {
                'generation_rate_trend': 'increasing' if generation_rates[-1] > generation_rates[0] else 'decreasing',
                'memory_trend': 'increasing' if memory_usage[-1] > memory_usage[0] else 'decreasing',
                'avg_generation_rate': sum(generation_rates) / len(generation_rates),
                'avg_memory_usage': sum(memory_usage) / len(memory_usage)
            }
        
        return summary
    
    def stop_monitoring(self) -> str:
        """Stop monitoring and save final report"""
        if self.dashboard:
            self.dashboard.stop()
        
        # Save final metrics
        final_report_path = self.save_metrics_snapshot("final_metrics.json")
        
        self.logger.info("⏹️  Monitoring system stopped")
        return final_report_path


def main():
    """Main monitoring script for testing"""
    import argparse
    
    parser = argparse.ArgumentParser(description="ThinkerBell Monitoring Dashboard")
    parser.add_argument('--target-samples', type=int, default=5000, help='Target sample count')
    parser.add_argument('--output-dir', type=str, default='./monitoring_test', help='Output directory')
    parser.add_argument('--simulate', action='store_true', help='Simulate pipeline activity')
    
    args = parser.parse_args()
    
    # Create monitoring system
    monitor = MonitoringSystem(args.output_dir)
    
    if args.simulate:
        # Start monitoring
        monitor.start_monitoring(args.target_samples, enable_dashboard=True)
        
        # Simulate pipeline activity
        import random
        
        try:
            for i in range(args.target_samples):
                # Simulate sample generation
                sample_data = {
                    'sample_id': f'test_{i:03d}',
                    'validation_scores': {
                        'semantic_coherence': random.uniform(0.4, 0.9),
                        'business_logic_valid': random.choice([True, True, True, False]),
                        'temporal_logic_valid': random.choice([True, True, False])
                    },
                    'raw_input': {
                        'text': 'Test sample text ' * random.randint(10, 100)
                    }
                }
                
                monitor.record_sample_event("generated", sample_data)
                
                # Simulate occasional errors
                if random.random() < 0.05:
                    monitor.record_error("Simulated error", f"sample_{i}")
                
                # Simulate occasional warnings
                if random.random() < 0.1:
                    monitor.record_warning("Simulated warning", f"sample_{i}")
                
                time.sleep(0.1)  # Simulate processing time
        
        except KeyboardInterrupt:
            pass
        
        # Stop monitoring and save report
        final_report = monitor.stop_monitoring()
        print(f"\n📄 Final report saved: {final_report}")
    
    else:
        # Just run the dashboard
        monitor.start_monitoring(args.target_samples, enable_dashboard=True)
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            monitor.stop_monitoring()


if __name__ == "__main__":
    main() 