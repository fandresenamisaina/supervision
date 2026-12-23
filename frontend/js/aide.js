// Aide au diagnostic : causes, étapes de dépannage et vérification
(() => {
    const r = String.raw;
    const GUIDE = {
        cpu: {
            t: "CPU élevé", m: "Le processeur est presque saturé (90 % ou plus) : la machine ralentit.",
            c: "Programme bloqué en boucle, antivirus en analyse, mise à jour en cours, trop de services.",
            s: ["Repérer le programme le plus gourmand.", "Fermer ou redémarrer ce programme s’il n’est pas indispensable.", "Désactiver les programmes inutiles au démarrage.", "Si la charge reste haute : redémarrer, puis lancer une analyse antivirus."],
            w: r`powershell "Get-Process | Sort-Object CPU -Descending | Select-Object -First 10"`, l: "ps aux --sort=-%cpu | head",
            v: "Le CPU reste sous 90 % pendant plusieurs relevés."
        },
        ram: {
            t: "RAM saturée", m: "La mémoire est presque pleine : le système utilise le disque, beaucoup plus lent.",
            c: "Trop d’applications ou d’onglets, fuite de mémoire, VM qui réserve trop de RAM.",
            s: ["Repérer les processus qui consomment le plus de mémoire.", "Fermer les applications et VM inutiles.", "Redémarrer le service dont la mémoire ne cesse de monter.", "Si cela revient souvent : ajouter de la RAM."],
            w: r`powershell "Get-Process | Sort-Object WS -Descending | Select-Object -First 10"`, l: "free -h && ps aux --sort=-%mem | head",
            v: "La RAM redescend sous 90 % et ne remonte pas sans raison."
        },
        disk: {
            t: "Disque presque plein", m: "Moins de 10 % d’espace libre : risque de plantage et d’échec des sauvegardes.",
            c: "Fichiers temporaires, journaux trop gros, téléchargements, disques de VM.",
            s: ["Trouver ce qui prend de la place.", "Vider la corbeille et les fichiers temporaires.", "Déplacer les gros fichiers vers un autre disque.", "Vérifier avant de supprimer un fichier inconnu."],
            w: "cleanmgr", l: "df -h && sudo du -xh / --max-depth=1 | sort -h",
            v: "Le disque repasse sous 90 %."
        },
        latency: {
            t: "Latence élevée", m: "La réponse réseau prend 200 ms ou plus.",
            c: "Wi-Fi faible, gros téléchargement, routeur surchargé, problème chez le fournisseur.",
            s: ["Comparer le ping vers la box et vers Internet.", "Arrêter les téléchargements et synchronisations.", "Passer en câble Ethernet ou se rapprocher du Wi-Fi.", "Redémarrer la box. Si seul Internet est lent, contacter le fournisseur."],
            w: "tracert 1.1.1.1", l: "traceroute 1.1.1.1", v: "La latence redescend sous 200 ms."
        },
        loss: {
            t: "Pertes de paquets", m: "Une partie des paquets envoyés n’arrive pas (20 % ou plus).",
            c: "Câble abîmé, Wi-Fi brouillé, réseau saturé, carte réseau ou pilote défaillant.",
            s: ["Vérifier ou changer le câble, sinon améliorer le signal Wi-Fi.", "Envoyer une série de pings pour confirmer.", "Redémarrer la carte réseau et la box.", "Mettre à jour le pilote réseau."],
            w: "ping -n 20 1.1.1.1", l: "ping -c 20 1.1.1.1", v: "La perte revient à 0 %."
        },
        ping: {
            t: "Ping sans réponse", m: "La cible ne répond pas du tout.",
            c: "Machine éteinte, réseau coupé, mauvaise adresse, pare-feu qui bloque le ping.",
            s: ["Vérifier que la cible est allumée et le câble ou Wi-Fi connecté.", "Vérifier sa propre adresse IP et la passerelle.", "Tester la passerelle, puis la cible.", "Vérifier le pare-feu : certaines machines ignorent le ping tout en fonctionnant."],
            w: "ipconfig /all", l: "ip a && ip route", v: "La pastille Ping redevient ✔."
        },
        port: {
            t: "Port fermé", m: "La machine répond peut-être, mais le service attendu n’écoute pas sur ce port.",
            c: "Service arrêté ou non installé (22 = SSH, 445 = partage Windows, 443 = HTTPS), pare-feu.",
            s: ["Noter le numéro de port affiché sur la carte.", "Vérifier si un programme écoute sur ce port.", "Démarrer le service concerné.", "Ajuster le pare-feu seulement pour le réseau local.", "Si ce port n’a pas à être surveillé, le retirer de agent/config.toml et relancer l’agent."],
            w: "netstat -ano | findstr LISTENING", l: "ss -ltnp", v: "La pastille du port redevient ✔."
        },
        agent: {
            t: "Agent silencieux ou données anciennes", m: "La machine n’envoie plus de rapports.",
            c: "Agent fermé, machine éteinte ou en veille, API arrêtée, clé incorrecte.",
            s: ["Vérifier que la machine est allumée.", "Vérifier que la fenêtre API est ouverte.", "Relancer l’agent depuis le dossier agent et lire ses messages.", "HTTP 401 : AGENT_KEY est fausse dans agent/.env.", "HTTP 403 : l’agent est désactivé, il faut le réactiver avec la clé admin."],
            w: "python agent.py", l: "python3 agent.py", v: "Le relevé affiche de nouveau un âge de quelques secondes."
        },
        api: {
            t: "Problème de connexion à l’API", m: "La page ne reçoit pas les données.",
            c: "API arrêtée, mauvaise adresse, mauvaise clé, CORS, trop de requêtes.",
            s: ["Vérifier que la fenêtre API est ouverte, sans erreur.", "Ouvrir http://127.0.0.1:8000/health : la réponse doit contenir ok.", "Ouvrir la page avec 127.0.0.1:5500 et non localhost.", "Clé refusée : recopier READ_KEY depuis backend/.env.", "HTTP 429 : attendre une minute."],
            w: "curl http://127.0.0.1:8000/health", l: "curl http://127.0.0.1:8000/health", v: "Le bandeau d’erreur disparaît."
        }
    };
    // Reconnaît les titres des modes démo et Live
    const TESTS = {
        cpu: /\bcpu\b/i, ram: /\bram\b/i, disk: /\bdisque?\b/i, latency: /latence|\blatency\b/i,
        loss: /\bpertes\b|\bloss\b/i, ping: /ping sans|ping_down/i, port: /port fermé|port_down/i, agent: /agent_silent/i
    };
    const find = (text) => {
        const title = text.slice(text.indexOf(" : ") + 1);  // ignore le nom de la machine
        return Object.keys(TESTS).filter((k) => TESTS[k].test(title));
    };

    function problems(card) {
        const keys = new Set();
        const [cpu, ram, disk] = [...card.querySelectorAll(".m span:last-child")].map((e) => parseFloat(e.textContent));
        const [lat, loss] = [...card.querySelectorAll(".net b")].map((e) => parseFloat(e.textContent));
        if (cpu >= 90) keys.add("cpu");
        if (ram >= 90) keys.add("ram");
        if (disk >= 90) keys.add("disk");
        if (lat >= 200) keys.add("latency");
        if (loss >= 20) keys.add("loss");
        card.querySelectorAll(".ports .x").forEach((e) => keys.add(e.textContent.startsWith("Ping") ? "ping" : "port"));
        if (card.classList.contains("mute")) keys.add("agent");
        return [...keys];
    }

    document.head.insertAdjacentHTML("beforeend", `<style>
    #aide { margin:auto; width:min(640px,94vw); max-height:88vh; padding:20px; color:var(--text);
      background:var(--panel); border:1px solid var(--line); border-radius:16px }
    #aide::backdrop { background:#000a; backdrop-filter:blur(4px) }
    #aide[open] { animation:in .35s }
    #aide details { margin-top:12px; padding:10px 14px; border:1px solid var(--line); border-radius:10px }
    #aide summary { cursor:pointer; font-weight:600 }
    #aide p, #aide ol { margin-top:10px }
    #aide ol { padding-left:22px }
    #aide pre { margin-top:4px; padding:10px; background:var(--bg); border-radius:8px; white-space:pre-wrap; overflow-wrap:anywhere; user-select:all }
    .card, #log li, #banner { cursor:help }
  </style>`);
    const box = document.createElement("dialog");
    box.id = "aide";
    document.body.append(box);

    function show(title, keys, open) {
        box.innerHTML = `<h2></h2>` + keys.map((k) => {
            const g = GUIDE[k];
            return `<details ${open ? "open" : ""}><summary>${g.t}</summary>
        <p><b>Signification :</b> ${g.m}</p><p><b>Causes probables :</b> ${g.c}</p>
        <p><b>Étapes :</b></p><ol>${g.s.map((s) => `<li>${s}</li>`).join("")}</ol>
        <p>Windows :</p><pre>${g.w}</pre><p>Linux :</p><pre>${g.l}</pre>
        <p><b>C’est réparé si :</b> ${g.v}</p></details>`;
        }).join("") + `<form method="dialog"><p><button>Fermer</button></p></form>`;
        box.querySelector("h2").textContent = title;
        if (!box.open) box.showModal();
    }

    const all = () => show("Guide de dépannage", Object.keys(GUIDE), false);
    const button = document.createElement("button");
    button.textContent = "Guide de dépannage";
    button.onclick = all;
    document.querySelector("header").append(button);

    document.addEventListener("click", (e) => {
        const card = e.target.closest(".card"), item = e.target.closest("#log li");
        if (card) {
            const keys = problems(card), name = card.querySelector("h2").textContent;
            keys.length ? show("Diagnostic : " + name, keys, true)
                : show(name + " : aucun problème détecté. Voici le guide complet.", Object.keys(GUIDE), false);
        } else if (item) {
            const title = item.querySelector("p")?.textContent;
            if (!title) return all();
            const keys = find(title);
            keys.length ? show(title, keys, true) : all();
        } else if (e.target.closest("#banner")) show("Connexion à l’API", ["api"], true);
    });
})();