import json,random,hashlib,re
from collections import deque
from pathlib import Path
P=Path(__file__).parent
q=json.loads((P/'queues.json').read_text()); features=json.loads((P/'structure_features.json').read_text())
actors=list(q['actors']); pools={a:deque(q['actors'][a]['incoming_queue']) for a in actors}
R=random.Random(314)
events=[]
# 31 * 40 =1240 exchanges in 1488sec, 1.2 seconds each. Final 11sec credits replace final events.
for idx in range(1240):
 a=actors[(idx+idx//19)%5]; b=actors[(actors.index(a)+1+(idx//37)%4)%5]
 if a==b:b=actors[(actors.index(a)+2)%5]
 question_id=pools[a].popleft() if pools[a] else q['actors'][a]['incoming_queue'][idx%len(q['actors'][a]['incoming_queue'])]
 qq=q['questions'][question_id]; pools[a].append(question_id)
 if (idx%3)==0:pools[b].append(question_id)
 op=['say','vet','swap','sew','push','pop','negate'][idx%7]
 density=features[idx%6]['edge_density']
 # destination depends on chosen question and structural input
 digest=int(hashlib.sha256((question_id+str(idx//5)).encode()).hexdigest()[:8],16)
 site=(digest+int(density*1000)+idx//27)%9
 x=95+(site%3)*225+R.randint(-24,24)
 y=155+(site//3)*112+R.randint(-12,12)
 words=re.findall(r"[A-Za-z0-9]+",qq['question'])
 # utterance is tiny, question itself retained in the full event log
 start=(idx//7)%max(1,len(words)-5)
 token=' '.join(words[start:start+5])
 events.append({'i':idx,'ms':idx*1200,'from':a,'to':b,'id':question_id,'operation':op,'utterance':token,'site':site,'target':[x,y],'source':qq['source'],'page':qq['page'],'status':'OPEN'})
# preserve Q0 reserved, no invented outcome
(P/'events.json').write_text(json.dumps({'seed':314,'opening_question':q['opening_question_slot'],'events':events},indent=2))
print('events',len(events))
