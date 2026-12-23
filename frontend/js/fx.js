const Fx = (() => {
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

    function confetti(x, y) {
        if (calm) return;
        for (let i = 0; i < 40; i++) {
            const c = document.createElement("i");
            c.className = "confetti";
            c.style.cssText = `left:${x}px;top:${y}px;background:hsl(${Math.random() * 360} 90% 65%)`;
            document.body.append(c);
            const dx = Math.random() * 300 - 150, dy = -Math.random() * 180 - 40;
            c.animate([
                { transform: "none" },
                { transform: `translate(${dx}px,${dy}px) rotate(300deg)`, offset: .4 },
                { transform: `translate(${dx * 1.3}px,${dy + 320}px) rotate(800deg)`, opacity: 0 }
            ], { duration: 1400, easing: "ease-out" }).onfinish = () => c.remove();
        }
    }

    // Met à jour les éléments existants au lieu de tout recréer
    function sync(old, neu) {
        if (old.nodeName !== neu.nodeName) return old.replaceWith(neu.cloneNode(true));
        if (old.nodeType === 3) {
            if (old.data !== neu.data) old.data = neu.data;
            return;
        }
        if (old.nodeType !== 1) return;
        const recovered = !old.classList.contains("res") && neu.classList.contains("res");
        for (const a of [...old.attributes])
            if (a.name !== "style" && !neu.hasAttribute(a.name)) old.removeAttribute(a.name);
        for (const a of neu.attributes)
            if (old.getAttribute(a.name) !== a.value) old.setAttribute(a.name, a.value);
        children(old, neu);
        if (recovered) {
            const r = old.getBoundingClientRect();
            confetti(r.left + r.width / 2, r.top + r.height / 3);
        }
    }

    function children(old, neu) {
        const a = [...old.childNodes], b = [...neu.childNodes];
        b.forEach((n, i) => a[i] ? sync(a[i], n) : old.append(n.cloneNode(true)));
        a.slice(b.length).forEach((n) => n.remove());
    }

    function paint(el, html) {
        const t = document.createElement("template");
        t.innerHTML = html;
        children(el, t.content);
    }

    // Inclinaison 3D et projecteur qui suivent la souris
    let last;
    function reset() {
        if (!last) return;
        for (const p of ["--x", "--y", "--rx", "--ry"]) last.style.removeProperty(p);
        last = null;
    }
    addEventListener("pointermove", (e) => {
        const card = e.target.closest?.(".card");
        if (card !== last) reset();
        if (!card || calm || e.pointerType !== "mouse") return;
        last = card;
        const r = card.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
        card.style.setProperty("--x", x + "px");
        card.style.setProperty("--y", y + "px");
        card.style.setProperty("--rx", (.5 - y / r.height) * 8 + "deg");
        card.style.setProperty("--ry", (x / r.width - .5) * 8 + "deg");
    });
    document.documentElement.addEventListener("pointerleave", reset);

    addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (b && e.clientX) {
            const r = b.getBoundingClientRect(), s = document.createElement("span");
            s.className = "ripple";
            s.style.left = e.clientX - r.left + "px";
            s.style.top = e.clientY - r.top + "px";
            b.append(s);
            setTimeout(() => s.remove(), 600);
        }
        // Surprise : triple clic sur le titre
        if (e.target.closest("h1") && e.detail === 3) {
            document.body.classList.add("party");
            confetti(innerWidth / 2, innerHeight / 3);
            setTimeout(() => document.body.classList.remove("party"), 5000);
        }
    });

    return { paint };
})();