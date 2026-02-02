import yt_dlp
import cv2
import os
import numpy as np
import matplotlib.pyplot as plt
import colorsys
import matplotlib as mpl
from mido import Message, MidiFile, MidiTrack

np.set_printoptions(suppress=True, precision=3, threshold=np.inf)

def new_vid(url, name):
    url_ID = url.split('/')[-1]
    filename = f"{url_ID}.mp4"
    with yt_dlp.YoutubeDL({"format": "bestvideo+bestaudio/best", "outtmpl": filename, "merge_output_format": "mp4", "quiet": False, 'ffmpeg_location': "C:\\ffmpeg\\bin"}) as ydl:
        ydl.download([url])

    cam = cv2.VideoCapture(filename)
    frames = []
    while cam.isOpened():
        ret, frame = cam.read()
        if not ret:
            break
        else:
            frames.append(frame)
            print(f"Number of Frames: {len(frames)}")
    cam.release()

    vid = np.array(frames)
    np.save(f"{name}.npy", vid)
    return cam

def display(frame_list):
    cv2.namedWindow('show', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('show', 1080, 1920)
    cv2.setWindowProperty('show', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.imshow('show', frame_list)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

def show_key(vid_array, keys, idxs, loc=540, thickness=1, f=np.random.randint(100,4100), c=[255,255,0]):
    frame = vid_array[f].copy()
    if isinstance(loc,int):
        loc = [loc]*len(idxs)
    if isinstance(thickness,int):
        thickness = [thickness]*len(idxs)
    for i,k in enumerate(idxs):
        frame[max(0,loc[i]-thickness[i]):loc[i], keys[k]] = c
    display(frame)

class Note:
    new_id = 0

    def __init__(self, id, frame, key, vertical_pos, note_length, known_len):
        self.id = id
        self.frames = [frame]
        self.all_pos = [vertical_pos]
        self.current = frame
        self.key = key
        self.pos = vertical_pos
        self.known = known_len
        self.known_idx = 1
        # continuously added to if not known_len
        self.length = note_length
        Note.new_id += 1
    
    def update(self, id, frame, pos, length, known, frames, active_ids):
        if id in active_ids:
            active_ids.remove(id)
        self.frames.append(frame)
        self.current = frame
        self.all_pos.append(pos)
        self.pos = pos
        if not self.known and known:
            self.known_idx = len(frames)
        self.known = known
        if self.known:
            self.length = round((self.length*(len(frames)-self.known_idx)+length)/(len(frames)-self.known_idx+1))

def note_exists(frame, key, pos, length, end, rate, active, window, max_gap):
    max_dist = rate/2
    max_len_diff = rate
    for note in active:
        if note.key==key and abs(note.pos+rate-pos)<=max_dist:
            if note.known:
                if abs(length-note.length)<=max_len_diff:
                    return True, note.id
            else:
                if note.length<=length+1:
                    return True, note.id
                # added
                elif all([note.key==key, not end]):
                    return True, note.id
        elif all([note.key==key, not end, note.pos+rate>=window[-1]-max_gap*2]):
            return True, note.id
        elif note.key==key:
            if not note.known:
                return True, note.id
            elif len(note.frames)-note.known_idx <= 1:
                return True, note.id
        if note.frames[0]==1100 and note.key==43 and key==43:
            print(note.pos, note.known)
    return False, None

def find_note(notes,id):
    for n in notes:
        if n.id==id:
            return n
    return None

def add_note(notes,active,max_gap,f,k,l,gap,length,first):
    new = Note(Note.new_id, f, k, l-gap, length, first>max_gap)
    notes.append(new)
    active.append(new)

def clear_actives(active, active_ids):
    for i in range(len(active)-1, -1, -1):
        if active[i].id in active_ids:
            if active[i].id==19:
                print(active[i].key)
            active.remove(active[i])

def plot_notes(notes,lower,upper):
    mpl.rcParams['axes3d.mouserotationstyle'] = 'azel'
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    x,y,z = [],[],[]
    dx,dy,dz = [],[],[]
    colors = []
    in_range = [n for n in notes if max([n.frames[0],lower]) <= min([n.frames[-1],upper])]
    for note in in_range:
        color = colorsys.hsv_to_rgb(np.random.random(), .7, .9)
        for pos, frame in zip(note.all_pos, note.frames):
            x.append(frame)
            dx.append(10**-3)
            y.append(pos-note.length+1)
            dy.append(note.length)
            z.append(note.key)
            dz.append(1)
            colors.append(color)
    ax.set_xlabel('Frame')
    ax.set_ylabel('Pixel Height')
    ax.set_zlabel('Key')
    ax.bar3d(x,y,z,dx,dy,dz,color=colors)
    plt.show()

def midi(times,lengths,key_ids):
    midi_on = list(zip((np.array(times)*1000).astype(int), np.array(key_ids)+21, ['note_on']*len(times)))
    midi_off = list(zip(((np.array(times)+np.array(lengths))*1000).astype(int), np.array(key_ids)+21, ['note_off']*len(times)))
    midi_notes = midi_on + midi_off
    midi_notes.sort(key=lambda x: x[0])
    mid = MidiFile()
    track = MidiTrack()
    mid.tracks.append(track)
    for i,m in enumerate(midi_notes):
        track.append(Message(m[2], note=m[1], velocity=64, time=m[0]-(midi_notes[i-1][0] if i>0 else 0)))
    mid.save(f"{song_name}.mid")
    return midi_notes

def generate_notes(url, song_name, base_color, window, frames):
    filename = f"{url.split('/')[-1]}.mp4"
    if not os.path.exists(filename):
        cam = new_vid(url, song_name)
    cam = cv2.VideoCapture(filename)
    vid_array = np.load(f"{song_name}.npy", mmap_mode='r')
    fps = cam.get(cv2.CAP_PROP_FPS)
    frame_count = cam.get(cv2.CAP_PROP_FRAME_COUNT)
    window = range(window[0],window[1]+1)
    #print(frame_count)

    starts = list(range(0,1920,37))
    ends = [s-3 if i>50 else s-1 for i,s in enumerate(starts[1:])] + [1917]
    black_idx = [1,3,4,6,7,8,10,11,13,14,15,17,18,20,21,22,24,25,27,28,29,31,32,34,35,36,38,39,41,42,43,45,46,48,49,50]
    start_offset = [6,17,12,18,14,8,18,11,20,15,9,18,11,19,14,6,17,9,17,11,5,13,6,14,9,5,12,6,15,9,5,13,8,15,12,7]
    end_offset = [14,6,13,2,8,12,5,11,3,7,13,5,13,3,8,13,5,13,4,9,16,9,15,7,12,18,9,16,7,11,16,8,15,5,8,11]
    end_offset = [end_offset[i]+2 if i<=20 else end_offset[i] for i in range(36)]

    black_idx, start_offset, end_offset = list(reversed(black_idx)), list(reversed(start_offset)), list(reversed(end_offset))
    for i,key in enumerate(black_idx):
        starts.insert(key, starts[key] - start_offset[i])
        ends.insert(key, ends[key-1] + end_offset[i])

    width = len(vid_array[0,0])
    ratio = width/1920
    for i in range(88):
        starts[i] = int(starts[i]*ratio)
        ends[i] = int(ends[i]*ratio)

    keys = [np.array(range(starts[i],ends[i]+1)) for i in range(len(starts))]
    if width==1920:
        keys = [np.maximum(0,k-2) for k in keys[:40]] + keys[40:]
        keys = keys[:57] + [np.minimum(k+2,width) for k in keys[57:]]
    elif width==1280:
        keys = [np.maximum(0,k-4) for k in keys[:57]] + keys[57:]
        keys = keys[:7] + [k-4 for k in keys[7:48]] + keys[48:]
        keys = keys[:15] + [k-4 for k in keys[15:40]] + keys[40:]
    
    threshold = .7*sum(base_color)
    max_gap, min_len, rate = 2, 5, 6
    notes, active, rates = [], [], [rate]
    #loc = np.random.randint(100,4100)
    loc = 1082
    #loc=175
    frames = range(loc,loc+10)
    print(loc)
    #display(vid_array[loc])
    #frames = range(frames[0],frames[1]+1)

    for f in frames:
        visible = [(np.mean(np.sum(vid_array[f, window[0]:window[-1], key], axis=2), axis=0)>threshold) for i,key in enumerate(keys)]
        active_ids = [n.id for n in active]
        rates.append([])
        rate = rates[-2]
        for k,key in enumerate(visible):
            gap, length, first, found = 0, 0, -1, False

            for l,layer in enumerate(key):
                if layer and found:
                    length += gap+1
                    gap = 0

                elif found:
                    gap += 1
                    if gap>max_gap and length>min_len:
                        exists, id = note_exists(f, k, l-gap, length, True, rate, active, window, max_gap)
                        if exists:
                            note = find_note(notes,id)
                            rates[-1].append(l-gap-note.pos)
                            note.update(id, f, l-gap, length, first>max_gap, frames, active_ids)
                        elif (k==0 and length>10) or k>0:
                            add_note(notes,active,max_gap,f,k,l,gap,length,first)
                        gap, length, first, found = 0, 0, -1, False
                    elif gap>max_gap:
                        found = False
                
                elif layer:
                    length, first, found = 1, l, True
                
                if l==window[-1]-window[0]-1 and found and length>min_len:
                    exists, id = note_exists(f, k, 0, 0, False, rate, active, window, max_gap)
                    if exists:
                        note = find_note(notes,id)
                        #print(note.frames, note.key, note.all_pos, note.length)
                        if first>max_gap:
                            note.update(id, f, round(note.all_pos[-1]+rate), note.length, True, frames, active_ids)
                        else:
                            note.update(id, f, round(note.all_pos[-1]+rate), round(note.length+rate), False, frames, active_ids)
                    elif (k==0 and length>10) or k>0:
                        add_note(notes,active,max_gap,f,k,l,gap,length,first)
        
        clear_actives(active, active_ids)
        if len(rates[-1])>0:
            rates[-1] = np.mean(rates[-1])
        else:
            rates[-1] = rates[-2]
        
        frame = frame = vid_array[f].copy()
        for n,note in enumerate(active):
            frame[window[0]+note.pos-note.length+1 : window[0]+note.pos, keys[note.key][:int(len(keys[note.key]))]] = [255,255,0]
        display(frame)

    note_lookup = {n.id : n for n in notes}
    # change back to 3-4
    min_frames = 1
    buffer = 200
    max_dist = 50
    filter = {1:[2], 4:[3], 6:[7], 9:[8], 11:[10,12], 13:[14], 16:[15], 18:[19], 21:[20], 23:[22,24], 25:[26], 28:[27], 30:[31], 33:[32], 35:[34,36], 37:[38], 40:[39], 42:[43], 45:[44], 47:[46,48], 49:[50], 52:[51], 54:[55], 57:[56], 59:[58,60], 61:[62], 64:[63], 66:[67], 69:[68], 71:[70,72], 73:[74], 76:[75], 78:[79], 81:[80], 83:[82,84], 85:[86]}
    #print(len(notes))
    for n in reversed(notes):
        print(n.frames, n.key, n.all_pos, n.length)
        if len(n.frames)<min_frames:
            notes.remove(n)
        elif n.key in filter:
            # more precise if compare overlap rather than start pos
            for ids in range(max(0,n.id-buffer), min(n.id+buffer,len(notes))):
                if ids in note_lookup:
                    temp = note_lookup[ids]
                    if temp.key in filter[n.key]:
                        p1,p2 = 0,2*max_dist
                        if n.frames[0] in temp.frames:
                            p1 = n.all_pos[0]
                            p2 = temp.all_pos[temp.frames.index(n.frames[0])]
                        elif temp.frames[0] in n.frames:
                            p1 = n.all_pos[n.frames.index(temp.frames[0])]
                            p2 = temp.all_pos[0]
                        if abs(p1-p2) < max_dist:
                            notes.remove(n)
                            break

    plot_notes(notes, loc, loc+20)
    times, key_ids, lengths = [], [], []
    #print(len(notes))
    for n in notes:
        #print(n.frames, n.key, n.all_pos, n.length)
        middle = int(len(n.frames)/2)
        div_factor = rates[n.frames[middle]-frames[0]+1] * fps
        times.append(round(float(n.frames[middle]/fps - n.all_pos[middle]/div_factor),3))
        key_ids.append(n.key)
        lengths.append(round(float(n.length/div_factor),3))
    
    np.save(f"{song_name}Midi.npy", midi(times,lengths,key_ids))
    note_len_key = list(zip(times,lengths,key_ids))
    np.save(f"{song_name}Notes.npy", sorted(note_len_key, key=lambda x:x[0]))

'''
song_name = 'Pirates'
url = 'https://youtu.be/2aBtDz87UK0'
base_color = (255, 4, 0)
window = (0,100)
frames = (75,4120)
'''
song_name = 'Interstellar'
url = 'https://youtu.be/4y33h81phKU'
base_color = (138, 28, 255)
window = (130,230)
frames = (75,3000)

#if not (os.path.exists(f"{song_name}Notes.npy") and os.path.exists(f"{song_name}Midi.npy")):
generate_notes(url, song_name, base_color, window, frames)
cam = cv2.VideoCapture(f"{url.split('/')[-1]}.mp4")
midi_notes = np.load(f"{song_name}Midi.npy", mmap_mode='r')
note_len_key = np.load(f"{song_name}Notes.npy", mmap_mode='r')
dt = [round((int(m[0])-int(midi_notes[i-1][0]))/1000,3) if i>0 else 0 for i,m in enumerate(midi_notes) if m[2]=='note_on']
fps = cam.get(cv2.CAP_PROP_FPS)
frame_count = cam.get(cv2.CAP_PROP_FRAME_COUNT)

weights = []
for n in dt:
    sum = 0
    for m in dt:
        if not any([n-m==0, n<fps**-1, m<fps**-1]):
            sum += min([(n-m)**-2, (10*fps)**2])
    weights.append(sum)
tempo = [dt[np.argmax(weights)]]
tempo_range = [(0,frame_count)]

#print(tempo[0])
#print(np.load('PiratesMidi.npy'))