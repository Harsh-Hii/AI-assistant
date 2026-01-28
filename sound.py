from playsound import playsound
import eel
@eel.expose
def playAssitantSound():
    music_dir="templates\\audio\\start_sound.mp3"
    playsound(music_dir)
    
@eel.expose
def mess_sound():
    music_dir="templates\\audio\\mess_sound.mp3"
    playsound(music_dir)
    
@eel.expose
def mic():
    music_dir="templates\\audio\\mic.mp3"
    playsound(music_dir)
    
