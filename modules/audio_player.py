import os
from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput


class WhiteNoiseType:
    RAIN = "rain"
    CAFE = "cafe"
    FOREST = "forest"
    WAVE = "wave"
    
    ALL = [RAIN, CAFE, FOREST, WAVE]
    NAMES = {
        RAIN: "雨声",
        CAFE: "咖啡厅",
        FOREST: "森林",
        WAVE: "海浪"
    }


class AudioPlayer(QObject):
    playback_state_changed = pyqtSignal(str, bool)
    volume_changed = pyqtSignal(str, int)

    def __init__(self, assets_dir: str = None):
        super().__init__()
        if assets_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            assets_dir = os.path.join(base_dir, "assets")
        self.assets_dir = assets_dir
        
        self.players: dict[str, QMediaPlayer] = {}
        self.audio_outputs: dict[str, QAudioOutput] = {}
        self.volumes: dict[str, int] = {}
        self.playing: dict[str, bool] = {}
        
        for noise_type in WhiteNoiseType.ALL:
            self._init_player(noise_type)

    def _init_player(self, noise_type: str):
        file_name = f"{noise_type}.wav"
        file_path = os.path.join(self.assets_dir, file_name)
        
        player = QMediaPlayer()
        audio_output = QAudioOutput()
        
        player.setAudioOutput(audio_output)
        player.setLoops(QMediaPlayer.Loops.Infinite)
        
        if os.path.exists(file_path):
            player.setSource(QUrl.fromLocalFile(file_path))
        
        self.players[noise_type] = player
        self.audio_outputs[noise_type] = audio_output
        self.volumes[noise_type] = 50
        self.playing[noise_type] = False
        
        audio_output.setVolume(self.volumes[noise_type] / 100.0)

    def play(self, noise_type: str):
        if noise_type not in self.players:
            return
        
        player = self.players[noise_type]
        if player.source().isEmpty():
            return
        
        player.play()
        self.playing[noise_type] = True
        self.playback_state_changed.emit(noise_type, True)

    def pause(self, noise_type: str):
        if noise_type not in self.players:
            return
        
        player = self.players[noise_type]
        player.pause()
        self.playing[noise_type] = False
        self.playback_state_changed.emit(noise_type, False)

    def stop_all(self):
        for noise_type in list(self.players.keys()):
            self.pause(noise_type)

    def set_volume(self, noise_type: str, volume: int):
        if noise_type not in self.audio_outputs:
            return
        
        volume = max(0, min(100, volume))
        self.volumes[noise_type] = volume
        self.audio_outputs[noise_type].setVolume(volume / 100.0)
        self.volume_changed.emit(noise_type, volume)

    def get_volume(self, noise_type: str) -> int:
        return self.volumes.get(noise_type, 50)

    def is_playing(self, noise_type: str) -> bool:
        return self.playing.get(noise_type, False)

    def toggle_playback(self, noise_type: str):
        if self.is_playing(noise_type):
            self.pause(noise_type)
        else:
            self.play(noise_type)
