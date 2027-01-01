"""Local web app: reader-first novel generation.

    storyforge serve [--port 8765] [--file my-novel.json]

The reader gives a premise and a rough direction, sets the AI-freedom
dial, and taps through chapters. Characters and timeline live in the
story bible drawer: visible and editable, but never required.
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .consistency import check_chapter
from .core import Chapter, Character, Project, TimelineEvent
from .generator import default_generator
from .twists import generate_secret_arc

UI = r"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>StoryForge</title>
<style>
:root{--bg:#0f1115;--card:#171a21;--line:#262b36;--text:#e8eaf0;--muted:#9aa3b2;--accent:#e8b34b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
header{padding:16px 24px;border-bottom:1px solid var(--line);display:flex;gap:12px;align-items:baseline}
header h1{font-size:20px;margin:0}header span{color:var(--muted);font-size:13px}
main{display:grid;grid-template-columns:320px 1fr 300px;gap:16px;padding:16px;max-width:1500px;margin:auto}
@media(max-width:1000px){main{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}
.card h2{font-size:14px;color:var(--muted);margin:0 0 12px;letter-spacing:.08em}
label{font-size:12px;color:var(--muted);display:block;margin:10px 0 4px}
input,textarea,select{width:100%;background:#0f1115;border:1px solid var(--line);
border-radius:8px;color:var(--text);padding:8px;font:inherit;font-size:14px}
textarea{resize:vertical;min-height:64px}
button{background:var(--accent);color:#141414;border:0;border-radius:8px;
padding:10px 16px;font-weight:600;cursor:pointer;width:100%;margin-top:12px}
button:disabled{opacity:.5}.ghost{background:transparent;color:var(--text);
border:1px solid var(--line);font-weight:400;text-align:left}
#chapter{white-space:pre-wrap;line-height:1.9;font-size:17px;min-height:300px}
#choices{display:grid;gap:8px;margin-top:16px}
.freedom-val{color:var(--accent);font-weight:700}
.item{border-top:1px solid var(--line);padding:8px 0;font-size:14px}
.item b{color:var(--accent)}.item small{color:var(--muted);display:block}
.issue{color:#ff8a80;font-size:13px;margin-top:8px}
</style></head><body>
<header><h1>StoryForge</h1><span id="tagline">给个大概方向，剩下的交给 AI。你是读者，不是作者。</span>
<span style="margin-left:auto"></span>
<label style="margin:0">🌐 <select id="uilang" style="width:auto">
<option value="zh">中文</option><option value="en">English</option>
<option value="es">Español</option><option value="ja">日本語</option>
</select></label>
<label style="margin:0">📚 <select id="novellang" style="width:auto">
<option value="auto">Auto</option><option value="zh">中文小说</option>
<option value="en">English novel</option><option value="es">Novela en español</option>
<option value="ja">日本語の小説</option><option value="ko">한국어 소설</option>
<option value="fr">Roman en français</option><option value="de">Deutscher Roman</option>
</select></label></header>
<main>
<section class="card"><h2 id="modeh">模式</h2>
<select id="mode">
<option value="reader">📖 读者模式：给方向，AI 写你没想过的剧情</option>
<option value="learn">🎓 学习模式：小说里学真实历史/语言/知识</option>
<option value="choose">🎮 自选模式：文字游戏，你的选择有后果</option>
<option value="roleplay">🎭 角色扮演：你扮演一个角色，打字或说话推进</option>
<option value="mystery">🔍 侦探模式：公平线索，你来指认凶手</option>
<option value="bedtime">🌙 睡前模式：安静治愈，听着入睡</option>
</select>
<div id="rolefields" style="display:none">
<label>你扮演的角色</label><input id="player" placeholder="例：林晚（留空则扮演主角）">
</div>
<div id="learnfields" style="display:none">
<label>学习科目</label><input id="subject" placeholder="唐朝历史 / 西班牙语 / 物理">
<label>水平</label><input id="level" placeholder="入门 / 高考 / B1">
<label>学习目标（逗号分隔）</label><input id="goals" placeholder="安史之乱, 科举制度">
</div>
<h2 id="dirh" style="margin-top:16px">故事方向</h2>
<label>书名</label><input id="title">
<label>一句话设定 / 大概方向</label><textarea id="premise" placeholder="例：一个落魄棋手在地下棋局里赌上了自己的记忆"></textarea>
<label>类型</label><input id="genre" placeholder="悬疑 / 都市 / 玄幻 / 言情">
<label>基调</label><input id="tone" placeholder="冷峻、慢热、反转多">
<label>禁忌（不要出现）</label><input id="taboos" placeholder="例：不要超自然，不要主角光环">
<label>AI 自由度 <span class="freedom-val" id="fval"></span></label>
<input type="range" id="freedom" min="0" max="100" value="80">
<label>情感强度 <span class="freedom-val" id="ival"></span></label>
<input type="range" id="intensity" min="0" max="100" value="30">
<label style="font-size:13px"><input type="checkbox" id="adult" style="width:auto">
 我已满 18 岁（强度 &gt; 60 时需要）</label>
<small id="fdesc" style="color:var(--muted)"></small>
<label id="steerlabel">下一章你想往哪走（可空，空着就是让 AI 给你惊喜）</label>
<textarea id="steering" placeholder="例：多一点感情线，少打斗"></textarea>
<button class="ghost" id="mic">🎤 按住说话（语音输入）</button>
<label><input type="checkbox" id="surprise" checked style="width:auto">
 惊喜引擎：AI 在后台埋你不知道的反转，提前铺垫、到期揭晓</label>
<button id="gen">生成下一章</button>
<div id="issues"></div>
</section>
<section class="card"><h2 id="chtitle">正文</h2>
<div id="chapter">填好左边，点「生成下一章」。人物和时间线在右边，AI 会自动维护，你也可以改。</div>
<div id="choices"></div>
</section>
<aside class="card"><h2 id="stateh">状态（自选模式）</h2>
<div id="gamestate"><small>暂无</small></div>
<h2 id="bibleh" style="margin-top:20px">故事圣经（AI 自动维护）</h2>
<div id="characters"></div>
<label>加人物（名字 / 身份 / 一句话）</label>
<input id="newchar" placeholder="林晚 / 主角 / 棋手，记忆有缺口">
<button class="ghost" id="addchar">+ 加人物</button>
<h2 id="tlh" style="margin-top:20px">时间线</h2>
<div id="timeline"></div>
<label>加事件（时间 / 事件，前面加 ! 表示锁定）</label>
<input id="newevent" placeholder="!三年前 / 主角输掉了记忆">
<button class="ghost" id="addevent">+ 加事件</button>
</aside>
</main>
<script>
const $=id=>document.getElementById(id);
let project=null;
const I18N={
 zh:{tagline:"给个大概方向，剩下的交给 AI。你是读者，不是作者。",modeh:"模式",
  dirh:"故事方向",stateh:"状态（自选模式）",bibleh:"故事圣经（AI 自动维护）",
  tlh:"时间线",gen:"生成下一章",writing:"AI 正在写…"},
 en:{tagline:"Give a rough direction. AI writes the novel. You are the reader, not the author.",
  modeh:"Mode",dirh:"Story direction",stateh:"State (choose mode)",
  bibleh:"Story bible (AI-maintained)",tlh:"Timeline",
  gen:"Generate next chapter",writing:"AI is writing…"},
 es:{tagline:"Da una dirección general. La IA escribe la novela. Eres el lector, no el autor.",
  modeh:"Modo",dirh:"Dirección de la historia",stateh:"Estado (modo elección)",
  bibleh:"Biblia de la historia (mantenida por IA)",tlh:"Línea de tiempo",
  gen:"Generar el siguiente capítulo",writing:"La IA está escribiendo…"},
 ja:{tagline:"大まかな方向をください。AIが小説を書きます。あなたは読者です。",
  modeh:"モード",dirh:"物語の方向",stateh:"状態（選択モード）",
  bibleh:"ストーリーバイブル（AIが管理）",tlh:"タイムライン",
  gen:"次の章を生成",writing:"AIが書いています…"}};
let uiLang=localStorage.getItem("sf-lang")||"zh";
function applyLang(){$("uilang").value=uiLang;const t=I18N[uiLang];
 for(const k of["tagline","modeh","dirh","stateh","bibleh","tlh"])
  $(k).textContent=t[k];
 $("gen").textContent=t.gen;document.documentElement.lang=uiLang}
$("uilang").onchange=()=>{uiLang=$("uilang").value;
 localStorage.setItem("sf-lang",uiLang);applyLang()};
function fdesc(v){return v<=25?"严格模式：只扩写大纲，不发明新人物新事件":
 v<=60?"平衡模式：可发明场景细节，不改人物与锁定事件":
 "读者模式：AI 自由发明你没想过的剧情，只守设定与禁忌"}
function syncFreedom(){$("fval").textContent=$("freedom").value;
 $("fdesc").textContent=fdesc(+$("freedom").value)}
$("freedom").oninput=syncFreedom;
function syncIntensity(){$("ival").textContent=$("intensity").value}
$("intensity").oninput=syncIntensity;syncIntensity();
async function api(path,body){const r=await fetch(path,{method:body?"POST":"GET",
 headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
 return r.json()}
$("mode").onchange=()=>{$("learnfields").style.display=
 $("mode").value==="learn"?"block":"none";
 $("rolefields").style.display=$("mode").value==="roleplay"?"block":"none";
 $("steerlabel").textContent=$("mode").value==="roleplay"?
  "你的台词 / 行动（打字或点麦克风说话）":
  "下一章你想往哪走（可空，空着就是让 AI 给你惊喜）"};
$("mic").onclick=()=>{const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR){$("mic").textContent="🎤 当前浏览器不支持语音输入，请打字";return}
 const rec=new SR();rec.lang={zh:"zh-CN",en:"en-US",es:"es-ES",ja:"ja-JP"}[uiLang]||"zh-CN";rec.interimResults=false;
 $("mic").textContent="🎤 正在听…说完自动填入";
 rec.onresult=e=>{$("steering").value=e.results[0][0].transcript;
  $("mic").textContent="🎤 按住说话（语音输入）"};
 rec.onerror=()=>{$("mic").textContent="🎤 没听清，再试一次"};
 rec.start()};
function render(){
 $("mode").value=project.mode||"reader";$("mode").onchange();
 $("player").value=project.player_character||"";
 $("novellang").value=project.language||"auto";applyLang();
 $("subject").value=project.learning_subject||"";
 $("level").value=project.learning_level||"";
 $("goals").value=(project.learning_goals||[]).join(",");
 const stats=Object.entries(project.stats||{}).map(([k,v])=>k+" "+v).join(" · ");
 $("gamestate").innerHTML=(stats||project.inventory?.length)?
  `<div class="item">${stats}<small>物品：${(project.inventory||[]).join("、")||"无"}</small></div>`
  :"<small>暂无（自选模式生成后出现）</small>";
 $("title").value=project.title||"";$("premise").value=project.premise||"";
 $("genre").value=project.genre||"";$("tone").value=project.tone||"";
 $("freedom").value=project.default_freedom??80;syncFreedom();
 $("characters").innerHTML=project.characters.map(c=>
  `<div class="item"><b>${c.name}</b> ${c.role||""} · ${c.status}
   <small>${c.description||""}</small></div>`).join("")||"<small>暂无</small>";
 $("timeline").innerHTML=[...project.timeline].sort((a,b)=>a.order-b.order).map(e=>
  `<div class="item"><b>${e.when||""}</b> ${e.locked?"🔒":""} ${e.title}
   <small>${e.description||""}</small></div>`).join("")||"<small>暂无</small>";
 const last=project.chapters[project.chapters.length-1];
 if(last&&last.text){$("chtitle").textContent="第 "+last.number+" 章"+(last.title?" · "+last.title:"");
  $("chapter").textContent=last.text}
}
async function load(){project=await api("/api/project");render()}
$("addchar").onclick=async()=>{const p=$("newchar").value.split("/").map(s=>s.trim());
 if(!p[0])return;project=await api("/api/characters",
 {name:p[0],role:p[1]||"",description:p[2]||""});$("newchar").value="";render()};
$("addevent").onclick=async()=>{let v=$("newevent").value.trim();if(!v)return;
 const locked=v.startsWith("!");v=v.replace(/^!/,"");
 const p=v.split("/").map(s=>s.trim());
 project=await api("/api/timeline",{when:p[0]||"",title:p[1]||p[0],locked});
 $("newevent").value="";render()};
async function generate(steering){
 $("gen").disabled=true;$("gen").textContent="AI 正在写…";
 const r=await api("/api/generate",{title:$("title").value,premise:$("premise").value,
  genre:$("genre").value,tone:$("tone").value,taboos:$("taboos").value,
  mode:$("mode").value,player_character:$("player").value,
  language:$("novellang").value,surprise_engine:$("surprise").checked,
  intensity:+$("intensity").value,adult_confirmed:$("adult").checked,
  learning_subject:$("subject").value,
  learning_level:$("level").value,learning_goals:$("goals").value,
  freedom:+$("freedom").value,steering:steering??$("steering").value});
 project=r.project;render();
 $("choices").innerHTML="<label>接下来你想看哪条线？（点一个，或自己写方向再生成）</label>"+
  r.choices.map(c=>`<button class="ghost choice">${c}</button>`).join("");
 document.querySelectorAll(".choice").forEach(b=>b.onclick=()=>generate(b.textContent));
 $("issues").innerHTML=r.issues.map(i=>`<div class="issue">⚠ ${i.message}</div>`).join("");
 $("steering").value="";$("gen").disabled=false;$("gen").textContent="生成下一章";
 window.scrollTo({top:0,behavior:"smooth"})}
$("gen").onclick=()=>generate();
load();
</script></body></html>"""


class App:
    def __init__(self, path: Path) -> None:
        self.path = path
        if path.exists():
            self.project = Project.load(path)
        else:
            self.project = Project(title="未命名小说", default_freedom=80)
        self.generator = default_generator()
        self.taboos = ""

    def save(self) -> None:
        self.project.save(self.path)

    def public_project(self) -> dict:
        data = self.project.to_dict()
        data.pop("secret_twists", None)  # surprises stay secret
        return data

    def generate(self, payload: dict) -> dict:
        p = self.project
        for key in ("title", "premise", "genre", "tone", "mode",
                    "learning_subject", "learning_level",
                    "player_character", "language"):
            if payload.get(key):
                setattr(p, key, payload[key])
        if payload.get("learning_goals"):
            p.learning_goals = [g.strip() for g in
                                str(payload["learning_goals"]).split(",")
                                if g.strip()]
        self.taboos = payload.get("taboos", self.taboos)
        freedom = int(payload.get("freedom", p.default_freedom))
        p.default_freedom = freedom
        if "surprise_engine" in payload:
            p.surprise_engine = bool(payload["surprise_engine"])
        if "intensity" in payload:
            p.intensity = max(0, min(100, int(payload["intensity"])))
        if "adult_confirmed" in payload:
            p.adult_confirmed = bool(payload["adult_confirmed"])
        if p.intensity > 60 and not p.adult_confirmed:
            p.intensity = 60  # age gate: cap until 18+ confirmed
        if p.surprise_engine and not p.secret_twists and p.premise:
            arc = generate_secret_arc(p.title, p.premise, p.language)
            p.secret_twists = [vars(t) for t in arc.twists]
        number = max([c.number for c in p.chapters], default=0) + 1
        chapter = Chapter(number=number, freedom=freedom, status="drafted")
        result = self.generator.generate(
            p, chapter, steering=payload.get("steering", ""),
            taboos=self.taboos)
        chapter.text = result.text
        p.chapters.append(chapter)
        delta = result.state_delta or {}
        for stat, change in (delta.get("stats") or {}).items():
            p.stats[stat] = p.stats.get(stat, 0) + change
        for item in delta.get("items_add") or []:
            if item not in p.inventory:
                p.inventory.append(item)
        for flag in delta.get("flags_add") or []:
            if flag not in p.flags:
                p.flags.append(flag)
        for clue in delta.get("clues_add") or []:
            if clue not in p.clues:
                p.clues.append(clue)
        for twist in p.secret_twists:
            if twist["reveal_chapter"] <= number:
                twist["revealed"] = True
        issues = check_chapter(p, chapter)
        self.save()
        return {"project": self.public_project(), "choices": result.choices,
                "issues": [{"severity": i.severity, "message": i.message}
                           for i in issues]}


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet
            pass

        def _send(self, body: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data: dict) -> None:
            self._send(json.dumps(data, ensure_ascii=False).encode(),
                       "application/json; charset=utf-8")

        def do_GET(self):
            if self.path == "/api/project":
                self._json(app.public_project())
            elif self.path == "/api/export":
                self._send(app.project.export_markdown().encode(),
                           "text/markdown; charset=utf-8")
            else:
                self._send(UI.encode(), "text/html; charset=utf-8")

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/generate":
                self._json(app.generate(payload))
            elif self.path == "/api/characters":
                app.project.characters.append(Character(**{
                    k: payload.get(k, "") for k in
                    ("name", "role", "description", "goals", "status")
                    if payload.get(k)}))
                app.save()
                self._json(app.public_project())
            elif self.path == "/api/timeline":
                order = max([e.order for e in app.project.timeline],
                            default=0) + 1
                app.project.timeline.append(TimelineEvent(
                    title=payload.get("title", ""),
                    when=payload.get("when", ""), order=order,
                    locked=bool(payload.get("locked"))))
                app.save()
                self._json(app.public_project())
            else:
                self.send_response(404)
                self.end_headers()

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="StoryForge web app")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--file", default="storyforge-project.json")
    args = parser.parse_args(argv)
    app = App(Path(args.file))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(app))
    print(f"StoryForge running at http://127.0.0.1:{args.port} "
          f"(project file: {args.file})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
