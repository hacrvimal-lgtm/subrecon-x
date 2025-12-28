from flask import Flask, render_template, request, jsonify
import os, socket, requests, threading
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)

results = []
progress = {"current": 0, "total": 0, "done": False}
stop_scan = False


@app.route("/", methods=["GET", "POST"])
def index():
    global results, progress, stop_scan

    if request.method == "POST":
        results.clear()
        progress = {"current": 0, "total": 0, "done": False}
        stop_scan = False

        domain = request.form["domain"]
        wordlist = request.files["wordlist"]

        os.makedirs("results", exist_ok=True)
        domain_dir = f"results/{domain}"
        os.makedirs(domain_dir, exist_ok=True)

        path = f"{domain_dir}/wordlist.txt"
        wordlist.save(path)

        threading.Thread(
            target=scan_engine,
            args=(domain, path, domain_dir),
            daemon=True
        ).start()

    return render_template("index.html")


# =====================
# SCANNER
# =====================
def scan_engine(domain, wordlist_path, save_dir):
    global progress, stop_scan

    with open(wordlist_path) as f:
        words = [w.strip() for w in f if w.strip()]

    progress["total"] = len(words)

    alive = open(f"{save_dir}/alive.txt", "w")
    dead = open(f"{save_dir}/dead.txt", "w")

    def worker(sub):
        global progress

        if stop_scan:
            return

        subdomain = f"{sub}.{domain}"

        try:
            ip = socket.gethostbyname(subdomain)

            try:
                r = requests.get(f"https://{subdomain}", timeout=4)
            except:
                r = requests.get(f"http://{subdomain}", timeout=4)

            title = get_title(r.text)

            alive.write(f"{subdomain} | {ip} | {r.status_code} | {title}\n")

            results.append({
                "sub": subdomain,
                "ip": ip,
                "status": r.status_code,
                "title": title
            })

        except:
            dead.write(subdomain + "\n")

        progress["current"] += 1

    with ThreadPoolExecutor(max_workers=50) as pool:
        pool.map(worker, words)

    alive.close()
    dead.close()
    progress["done"] = True


def get_title(html):
    try:
        s = html.lower().find("<title>")
        e = html.lower().find("</title>")
        return html[s+7:e][:60]
    except:
        return "-"


@app.route("/progress")
def get_progress():
    return jsonify(progress)


@app.route("/results")
def get_results():
    return jsonify(results)


@app.route("/stop")
def stop():
    global stop_scan
    stop_scan = True
    return "Stopped"


if __name__ == "__main__":
    app.run(debug=True)
