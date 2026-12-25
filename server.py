import os,json
import requests,chess
from flask import Flask,request,jsonify,send_from_directory

BASE=os.path.dirname(os.path.abspath(__file__))
app=Flask(__name__,static_folder=os.path.join(BASE,"static"))

@app.get("/")
def home():
    return send_from_directory(app.static_folder,"index.html")

@app.get("/health")
def health():
    return jsonify({"ok":True})

@app.post("/api/move")
def move_ai():
    key=os.getenv("OPENAI_API_KEY")
    model=os.getenv("OPENAI_MODEL")
    if not key or not model:
        return jsonify({"error":"Máy chủ chưa cấu hình OPENAI_API_KEY và OPENAI_MODEL. Hãy nhờ người lớn/quản trị viên cấu hình an toàn."}),503
    d=request.get_json(silent=True) or {}
    try:
        b=chess.Board(d.get("fen",""))
        if not b.is_valid() or b.turn!=chess.BLACK or b.is_game_over():
            return jsonify({"error":"Thế cờ không hợp lệ hoặc chưa đến lượt Đen."}),400
        history=[str(x)[:20] for x in d.get("history",[])[-100:]]
        chat=[]
        for x in d.get("messages",[])[-8:]:
            if x.get("role") in ("user","assistant"):
                chat.append({"role":x["role"],"content":str(x.get("content",""))[:700]})
        level={"easy":"Play simply.","normal":"Play at a balanced level.","hard":"Choose the strongest move you can."}.get(d.get("difficulty"),"Play at a balanced level.")
        system=("You play Black against a human playing White. Choose one legal move for the given FEN. "
                "Return ONLY JSON with keys uci and reply. uci must be legal UCI notation. "
                "reply must be a short friendly Vietnamese sentence. "+level)
        user={"fen":b.fen(),"move_history":history,"recent_chat":chat}
        r=requests.post("https://api.openai.com/v1/chat/completions",
          headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},
          json={"model":model,"messages":[{"role":"system","content":system},
              {"role":"user","content":json.dumps(user,ensure_ascii=False)}],
              "response_format":{"type":"json_object"},"temperature":0.2},timeout=60)
        if not r.ok:
            return jsonify({"error":"OpenAI API báo lỗi "+str(r.status_code)+". Kiểm tra model và quyền API."}),502
        obj=json.loads(r.json()["choices"][0]["message"]["content"])
        uci=str(obj.get("uci","")).strip()
        m=chess.Move.from_uci(uci)
        if m not in b.legal_moves:
            return jsonify({"error":"AI trả về nước đi không hợp lệ. Thử lại nhé."}),502
        san=b.san(m);b.push(m)
        return jsonify({"uci":uci,"san":san,"reply":str(obj.get("reply","Đến lượt bạn!"))[:400],"fen":b.fen()})
    except (ValueError,chess.InvalidMoveError):
        return jsonify({"error":"FEN hoặc nước đi không hợp lệ."}),400
    except requests.RequestException:
        return jsonify({"error":"Không kết nối được máy chủ AI. Kiểm tra Internet."}),502
    except Exception:
        app.logger.exception("AI move failed")
        return jsonify({"error":"Máy chủ gặp lỗi. Kiểm tra log."}),500

if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000,debug=False)
