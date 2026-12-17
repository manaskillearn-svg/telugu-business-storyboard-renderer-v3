import json, os, time, urllib.request, urllib.error
BASE="https://telugu-business-storyboard-renderer-v3-production.up.railway.app"
H={"Content-Type":"application/json"}
if os.getenv("RENDERER_API_KEY"): H["x-renderer-key"]=os.environ["RENDERER_API_KEY"]
def s(kind,dur,purpose,visual,roman,telugu,headline,items):
 return {"type":kind,"duration_seconds":dur,"purpose":purpose,"visual_prompt":visual,"presenter_action":"presenter_explains_with_open_hand","camera":"slow_push_in" if kind in ("hook","cta") else "gentle_push_in","transition":{"hook":"quick_illustrated_reveal","problem":"soft_wipe","solution":"illustrated_pop","benefit":"match_cut","cta":"clean_end_card"}[kind],"dialogue_te":roman,"dialogue_voice_te":telugu,"subtitle_te":roman,"board":{"headline":headline,"elements":[{"text":x} for x in items]}}
def b(name,typ,product,customer,color,scenes):
 return {"version":"3.10.0","style":"illustrated_storytelling","format":"1080x1920","fps":30,"project":{"business_name":name,"business_type":typ,"product_or_service":product,"target_customer":customer},"branding":{"brand_color":color,"cta":"Ippude sampradinchandi","text_color":"#FFFFFF"},"presenter":{"id":"main_presenter","consistent":True},"scenes":scenes}
topics=[
("cafe",b("Mana Cafe","restaurant","Fresh coffee, tea and snacks","College students and local families","#A65B35",[
s("hook",9,"Invite nearby customers into a welcoming cafe","Warm Indian cafe, barista preparing steaming filter coffee, inviting counter and customers entering","Coffee break kosam manchi place kosam chustunnara? Mana Cafe ki randi!","కాఫీ తాగడానికి మంచి ప్రదేశం కోసం చూస్తున్నారా? మన కేఫ్‌కు రండి!","Mee coffee break ki perfect place",["Fresh coffee","Cozy cafe"]),
s("problem",11,"Show the need for a comfortable break","Tired student and office worker on a crowded street noticing a calm cafe","Busy day madhyalo konchem relax avvali anipistunda? Bayata rush nundi break teesukondi.","బిజీ రోజులో కాస్త విశ్రాంతి కావాలనిపిస్తోందా? బయట రద్దీ నుంచి చిన్న విరామం తీసుకోండి.","A small break matters",["Relax","Refresh"]),
s("solution",11,"Show coffee and snacks prepared fresh","Barista pouring hot filter coffee and serving fresh snacks on a clean table, detailed cafe interior","Mana Cafe lo coffee, tea mariyu tasty snacks tho mee break ni enjoy cheyyandi.","మన కేఫ్‌లో కాఫీ, టీ మరియు రుచికరమైన స్నాక్స్‌తో మీ విరామాన్ని ఆస్వాదించండి.","Coffee and snacks",["Coffee","Tea","Snacks"]),
s("benefit",12,"Show a friendly place to meet and recharge","Two college friends chatting over coffee at a bright table, relaxed expressions, welcoming cafe","Friends tho kalavadaniki, konchem work cheyadaniki, leda peaceful ga time spend cheyadaniki idi manchi place.","స్నేహితులతో కలవడానికి, కొంచెం పని చేసుకోవడానికి లేదా ప్రశాంతంగా సమయం గడపడానికి ఇది మంచి ప్రదేశం.","Your friendly neighbourhood cafe",["Meet friends","Take a break"]),
s("cta",10,"Invite viewers to visit","Polished cafe closing shot with coffee cup, snack plate, warm signage and inviting entrance","Ee roje Mana Cafe ni visit cheyyandi. Mee coffee break ni special ga marchukondi!","ఈరోజే మన కేఫ్‌ను సందర్శించండి. మీ కాఫీ విరామాన్ని ప్రత్యేకంగా మార్చుకోండి!","Visit Mana Cafe",["Come in today"])
])),
("academy",b("Mana Academy","education","MPC subject coaching and study guidance","Intermediate students and parents","#256F9A",[
s("hook",9,"Address students who want structured study support","Intermediate student studying MPC books with a supportive mentor in a bright classroom","Intermediate subjects ni confidence tho nerchukovalani anukuntunnara? Mana Academy ni parichayam chesukondi.","ఇంటర్మీడియట్ సబ్జెక్టులను నమ్మకంగా నేర్చుకోవాలనుకుంటున్నారా? మన అకాడమీని పరిచయం చేసుకోండి!","Build your study confidence",["MPC guidance","Student support"]),
s("problem",11,"Show common study challenges","Student overwhelmed by maths physics chemistry notes while teacher helps organise a study plan","Maths, Physics, Chemistry topics ardham chesukovadam konnisarlu kastam avuthundi. Proper guidance mukhyam.","గణితం, భౌతికశాస్త్రం, రసాయనశాస్త్రం అర్థం చేసుకోవడం కొన్నిసార్లు కష్టమవుతుంది. సరైన మార్గదర్శకం ముఖ్యం.","Study challenges are real",["Doubts","Study planning"]),
s("solution",11,"Show guided lessons and doubt clearing","Teacher explaining algebra and physics diagram on classroom board as students ask questions","Mana Academy lo subject concepts, practice mariyu doubts clarification pai focus chestam.","మన అకాడమీలో సబ్జెక్ట్ భావనలు, సాధన మరియు సందేహాల నివృత్తిపై దృష్టి పెడతాం.","Learn step by step",["Concept clarity","Practice","Doubt support"]),
s("benefit",12,"Show consistent study habits","Student following a weekly timetable, solving practice questions, teacher giving feedback","Regular practice mariyu clear study plan tho mee preparation ni better ga organise chesukovachu.","నిరంతర సాధన మరియు స్పష్టమైన చదువు ప్రణాళికతో మీ సన్నద్ధతను మెరుగ్గా నిర్వహించుకోవచ్చు.","A stronger study routine",["Plan","Practice","Progress"]),
s("cta",10,"Invite students and parents to enquire","Confident student speaking with teacher at academy entrance and welcoming classroom","Course details mariyu timings kosam Mana Academy ni sampradinchandi. Mee learning journey ni start cheyyandi!","కోర్సు వివరాలు మరియు సమయాల కోసం మన అకాడమీని సంప్రదించండి. మీ అభ్యాస ప్రయాణాన్ని ప్రారంభించండి!","Talk to Mana Academy",["Enquire today"])
])),
("fashion",b("Siri Fashion Studio","retail clothing boutique","Sarees, ethnic wear and custom styling","Women and families shopping for occasions","#8B4F7D",[
s("hook",9,"Catch attention with occasion wear discovery","Indian woman browsing elegant sarees in boutique with vibrant textile displays and magenta gold palette","Special occasion kosam beautiful outfit kosam search chestunnara? Siri Fashion Studio ki welcome!","ప్రత్యేక సందర్భం కోసం అందమైన దుస్తులు వెతుకుతున్నారా? సిరి ఫ్యాషన్ స్టూడియోకు స్వాగతం!","Find your occasion style",["Sarees","Ethnic wear"]),
s("problem",11,"Show difficulty choosing the right outfit","Customer comparing outfits and colours for family celebration as stylist listens","Function ki outfit select cheyadam lo confusion vastunda? Mee style mariyu comfort rendu important.","ఫంక్షన్‌కు దుస్తులు ఎంచుకోవడంలో సందేహంగా ఉందా? మీ స్టైల్ మరియు సౌకర్యం రెండూ ముఖ్యం.","Style should feel like you",["Colour choices","Comfort"]),
s("solution",11,"Show boutique collection and styling help","Beautiful saree racks, folded ethnic wear, stylist helping customer choose fabric and colour","Siri Fashion Studio lo sarees, ethnic wear mariyu mee choice ki tagina styling options chudandi.","సిరి ఫ్యాషన్ స్టూడియోలో చీరలు, ఎత్నిక్ దుస్తులు మరియు మీ అభిరుచికి తగిన స్టైలింగ్ ఎంపికలు చూడండి.","Explore the collection",["Sarees","Ethnic styles","Styling"]),
s("benefit",12,"Show customer feeling confident in chosen outfit","Happy customer admiring her selected outfit in boutique mirror, family member smiling","Mee occasion ki suit ayye look ni choose chesukondi. Mee personal style ni confidence tho express cheyyandi.","మీ సందర్భానికి సరిపోయే రూపాన్ని ఎంచుకోండి. మీ వ్యక్తిగత శైలిని ఆత్మవిశ్వాసంతో వ్యక్తపరచండి.","Your style, your choice",["Personal style","Occasion ready"]),
s("cta",10,"Invite customers to browse the store","Polished boutique end card with elegant saree display, shopping bags and welcoming studio entrance","Mee next shopping kosam Siri Fashion Studio ni visit cheyyandi. Collection chudataniki ee roje randi!","మీ తదుపరి షాపింగ్ కోసం సిరి ఫ్యాషన్ స్టూడియోను సందర్శించండి. కలెక్షన్ చూడటానికి ఈరోజే రండి!","Visit Siri Fashion Studio",["Explore today"])
]))]
def call(url,payload=None):
 data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode()
 req=urllib.request.Request(url,data=data,headers=H,method="GET" if payload is None else "POST")
 try:
  with urllib.request.urlopen(req,timeout=30) as r: return json.loads(r.read().decode())
 except urllib.error.HTTPError as e: raise RuntimeError(f"{url} HTTP {e.code}: {e.read().decode(errors='replace')[:800]}")
jobs=[]
for slug,story in topics:
 out=call(BASE+"/render",{"storyboard":story})
 if not out.get("job_id"): raise RuntimeError(f"{slug} not queued: {out}")
 jobs.append({"topic":slug,"job_id":out["job_id"]})
deadline=time.time()+300
while time.time()<deadline and any(j.get("status")!="completed" for j in jobs):
 for j in jobs:
  if j.get("status")=="completed": continue
  st=call(BASE+"/status/"+j["job_id"])
  j["status"]=st.get("status")
  if j["status"]=="failed": raise RuntimeError(f"{j['topic']} failed: {st.get('error')}")
  if j["status"]=="completed":
   j.update(video_url=BASE+st["video_url"],media=st.get("media",{}),warnings=st.get("warnings",[]))
 time.sleep(3)
if any(j.get("status")!="completed" for j in jobs): raise TimeoutError(json.dumps(jobs))
for j in jobs:
 m=j.get("media",{})
 if m.get("width")!=1080 or m.get("height")!=1920 or m.get("audio_codec")!="aac": raise RuntimeError(f"Bad MP4 {j['topic']}: {m}")
 if any(("neural voiceover failed" in w.lower() or "fallback tts" in w.lower() or "old storyboard" in w.lower()) for w in j.get("warnings",[])): raise RuntimeError(f"Neural voice failed for {j['topic']}: {j['warnings']}")
result={"renderer_version":"3.10.0","voice":"te-IN-MohanNeural","reels":jobs}
with open("render-results.json","w",encoding="utf-8") as f: json.dump(result,f,ensure_ascii=False,indent=2)
with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:
 f.write("# Telugu business reel batch\\n\\n")
 for j in jobs: f.write(f"- **{j['topic']}** — {j['media'].get('duration_seconds')}s — {j['video_url']}\\n")
print(json.dumps(result,ensure_ascii=False))
