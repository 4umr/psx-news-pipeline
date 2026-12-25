import json,librosa
from faster_whisper import WhisperModel
m=WhisperModel("large-v3-turbo",device="cpu",compute_type="int8",cpu_threads=4)
for f in ('filer-Fenrir-a','filer-Algieba-h','filer-Sulafat-g'):
    x,_=librosa.load(f+'.wav',sr=16000); s,_=m.transcribe(x,language="ur",beam_size=3,word_timestamps=True)
    w=[(round(a.start,2),round(a.end,2),a.word.strip(),round(a.probability,2)) for q in s for a in q.words]; json.dump(w,open(f+'.json','w'),ensure_ascii=False); print('==',f,round(len(x)/16000,2)); print(' '.join(f'{t}@{a}' for a,b,t,p in w))
