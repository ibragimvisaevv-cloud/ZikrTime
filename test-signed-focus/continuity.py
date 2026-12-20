from common import *
def button(key):
 for i in range(10):
  t=ui();n=node(t,key)
  if n is not None:
   x,y,b,d=bounds(n)
   if d-y>32 and y<.86*H and d>.08*H:return t,n
   if d<.08*H:swipe(False);continue
  shell('input','swipe',W//2,int(H*.7),W//2,int(H*.46),510)
 raise AssertionError((key,texts(t)[:32]))
def goto():
 t,n=button('~Ответить на вопросы')
 click(n,'earn')
 t=ui()
 if node(t,'learning_level_1') is not None:
  tap('learning_level_1')
  tap('learning_level_confirm',4)
  t=ui()
 if node(t,'learning_skip') is not None or any('Подготовиться' in v for v in texts(t)):tap('learning_skip',3)
def question():
 t,n=find('learning_question',-3)
 matching=[q for q in bank if q['q']==n.get('text')]
 if len(matching)>1:matching=[q for q in matching if set(q['options']) & set(texts(t))]
 assert len(matching)==1,texts(t)
 return t,matching[0]
def answer(ix):
 t,q=question()
 t,n=button(q['options'][q['answer']])
 screen('choice-'+str(ix),t);click(n,'right-'+str(ix))
 t=ui();screen('after-answer-'+str(ix),t)
 event('selected',index=ix,question=q['id'],feedback=texts(t)[:20])
 return q
def verify_feedback(ix,q,final=False):
 key='learning_finish' if final else 'learning_next'
 t,n=button(key)
 screen('before-stop-'+str(ix),t)
 shell('am','force-stop',P)
 section('after-stop-'+str(ix))
 goto()
 t,restored=question()
 assert q['id']==restored['id'],(q['id'],restored['id'])
 t,n=button(key)
 screen('restored-'+str(ix),t)
 event('restored',index=ix,question=q['id'],same=True,actionKey=key,feedback=texts(t)[-18:])
 click(n,'advance-'+str(ix));time.sleep(.8)
def run():
 prepare();grant_standard();goto()
 q=answer(1)
 verify_feedback(1,q)
 q2=answer(2);assert q2['id']!=q['id']
 t,n=button('learning_next')
 click(n,'second-next');time.sleep(.8)
 q3=answer(3);assert q3['id'] not in {q['id'],q2['id']}
 verify_feedback(3,q3,True)
 t=see('receipt','~добавлено.*10')
 event('credited',labels=texts(t))
 for rot in (1,0):
  shell('settings','put','system','user_rotation',rot);time.sleep(3)
  t,n=find('~добавлено.*10',3)
  screen('rotation-'+str(rot),t)
  size=shell('wm','size')
  event('configuration',requested=rot,output=size,root=next(t.iter('node')).get('bounds',''))
 tap('Готово',5)
 for label in ('balance-before-stop','balance-after-stop'):
  if label.endswith('after-stop'):
   shell('am','force-stop',P);section('cold')
  t,n=find('~заработано сегодня',7)
  screen(label,t)
  event('continuity-balance',label=label,value=n.get('text'))
  assert 'заработано сегодня +10 мин' in n.get('text'),n.attrib
 assert 'Process: '+P not in shell('logcat','-b','crash','-d')
 assert not any(('am_crash' in s or 'am_anr' in s) and P in s for s in shell('logcat','-b','events','-d').splitlines())
 event('complete',tested='quiz restart')
guarded(run)
