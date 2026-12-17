/* Die Edenhoferin – Spieler und Suche. Ohne JavaScript bleiben der normale
   Audio-Player des Browsers und die vollständige Folgenliste erhalten. */
(function () {
  "use strict";

  /* ---------------------------------------------------------- Spieler */
  var ICON_PLAY = '<svg class="play" viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M4 2.5v11l9.5-5.5z"/></svg>';
  var ICON_PAUSE = '<svg class="pause" viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M3.5 2.5h3v11h-3zm6 0h3v11h-3z"/></svg>';
  var TEMPI = [1, 1.25, 1.5, 0.75];
  var alle = [];

  function zeit(s) {
    s = Math.max(0, Math.floor(s || 0));
    var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sek = s % 60;
    var mm = h ? String(m).padStart(2, "0") : String(m);
    return (h ? h + ":" : "") + mm + ":" + String(sek).padStart(2, "0");
  }

  function spieler(el) {
    var src = el.getAttribute("data-src");
    if (!src) return;
    var gesamt = parseFloat(el.getAttribute("data-dauer")) || 0;
    var titel = el.getAttribute("data-titel") || "Folge";
    var spotify = el.getAttribute("data-spotify") || "";
    // Die Audiodatei wird erst beim ersten Klick auf „Abspielen" geladen
    var audio = new Audio();
    audio.preload = "none";
    var geladen = false;
    alle.push(audio);

    var leiste = document.createElement("div");
    leiste.className = "spieler-leiste";
    leiste.innerHTML =
      '<button type="button" class="spieler-knopf" aria-label="Abspielen: ' + titel.replace(/"/g, "&quot;") + '">' + ICON_PLAY + ICON_PAUSE + "</button>" +
      '<input class="spieler-regler" type="range" min="0" step="1" value="0" aria-label="Position in der Folge">' +
      '<span class="spieler-zeit"><span class="jetzt">0:00</span> / <span class="ende"></span></span>' +
      '<button type="button" class="spieler-tempo" aria-label="Abspielgeschwindigkeit">1×</button>';
    el.appendChild(leiste);
    el.classList.add("bereit");

    var knopf = leiste.querySelector(".spieler-knopf");
    var regler = leiste.querySelector(".spieler-regler");
    var jetzt = leiste.querySelector(".jetzt");
    var ende = leiste.querySelector(".ende");
    var tempo = leiste.querySelector(".spieler-tempo");
    var ziehen = false, gewuenscht = null, tempoIdx = 0;

    function setzeGesamt(d) {
      if (!d || !isFinite(d)) return;
      gesamt = d;
      regler.max = Math.floor(d);
      ende.textContent = zeit(d);
    }
    function stand(t) {
      var p = gesamt ? (t / gesamt) * 100 : 0;
      regler.style.setProperty("--stand", p + "%");
      regler.setAttribute("aria-valuetext", zeit(t) + " von " + zeit(gesamt));
    }
    setzeGesamt(gesamt);
    stand(0);

    function laden() {
      if (!geladen) { audio.src = src; geladen = true; }
    }

    knopf.addEventListener("click", function () {
      laden();
      if (audio.paused) {
        alle.forEach(function (a) { if (a !== audio) a.pause(); });
        var p = audio.play();
        if (p && p.catch) p.catch(function () { fehler(); });
      } else {
        audio.pause();
      }
    });
    audio.addEventListener("play", function () { el.classList.add("spielt"); knopf.setAttribute("aria-label", "Pause"); });
    audio.addEventListener("pause", function () { el.classList.remove("spielt"); knopf.setAttribute("aria-label", "Abspielen: " + titel); });
    audio.addEventListener("loadedmetadata", function () {
      setzeGesamt(audio.duration);
      if (gewuenscht !== null) { audio.currentTime = gewuenscht; gewuenscht = null; }
      audio.playbackRate = TEMPI[tempoIdx];
    });
    audio.addEventListener("timeupdate", function () {
      if (ziehen) return;
      regler.value = Math.floor(audio.currentTime);
      jetzt.textContent = zeit(audio.currentTime);
      stand(audio.currentTime);
    });
    audio.addEventListener("error", fehler);

    regler.addEventListener("input", function () {
      ziehen = true;
      jetzt.textContent = zeit(+regler.value);
      stand(+regler.value);
    });
    regler.addEventListener("change", function () {
      ziehen = false;
      var t = +regler.value;
      if (audio.readyState > 0) { audio.currentTime = t; }
      else { gewuenscht = t; laden(); audio.load(); }
    });
    tempo.addEventListener("click", function () {
      tempoIdx = (tempoIdx + 1) % TEMPI.length;
      audio.playbackRate = TEMPI[tempoIdx];
      tempo.textContent = String(TEMPI[tempoIdx]).replace(".", ",") + "×";
    });

    function fehler() {
      el.classList.remove("spielt");
      if (el.querySelector(".spieler-fehler")) return;
      var p = document.createElement("p");
      p.className = "spieler-fehler";
      p.innerHTML = "Die Folge lässt sich hier gerade nicht abspielen. " + (spotify
        ? '<a href="' + spotify + '" target="_blank" rel="noopener">Bei Spotify anhören</a>'
        : '<a href="' + src + '" target="_blank" rel="noopener">Audiodatei öffnen</a>');
      el.appendChild(p);
    }
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-spieler]"), spieler);

  /* ---------------------------------------------------------- Archiv: Suche, Thema, Reihenfolge */
  var feld = document.getElementById("suche");
  if (feld) {
    document.querySelector(".werkzeuge").hidden = false;
    var liste = document.getElementById("liste");
    var eintraege = Array.prototype.slice.call(document.querySelectorAll(".eintrag[data-text]"));
    var meldung = document.getElementById("treffer");
    var leer = document.getElementById("keine-treffer");
    var themaKnoepfe = Array.prototype.slice.call(document.querySelectorAll("[data-thema]"));
    var folgeKnoepfe = Array.prototype.slice.call(document.querySelectorAll("[data-reihenfolge]"));
    var norm = function (s) { return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); };
    var thema = "", themaTitel = "", reihenfolge = "neu";
    eintraege.forEach(function (e) {
      e._t = norm(e.getAttribute("data-text"));
      e._th = " " + e.getAttribute("data-themen") + " ";
    });

    function anwenden() {
      var woerter = norm(feld.value.trim()).split(/\s+/).filter(Boolean);
      var n = 0;
      eintraege.forEach(function (e) {
        var ok = (!thema || e._th.indexOf(" " + thema + " ") !== -1) &&
                 woerter.every(function (w) { return e._t.indexOf(w) !== -1; });
        e.hidden = !ok;
        if (ok) n++;
      });
      Array.prototype.forEach.call(liste.querySelectorAll(".jahrgang"), function (g) {
        g.hidden = !g.querySelector(".eintrag:not([hidden])");
      });
      var zahl = n === 1 ? "1 Folge" : n + " Folgen";
      var text = "";
      if (thema && woerter.length) text = zahl + " zum Thema „" + themaTitel + "“ gefunden";
      else if (thema) text = zahl + " zum Thema „" + themaTitel + "“";
      else if (woerter.length) text = zahl + " gefunden";
      meldung.textContent = text;
      leer.hidden = n !== 0;
    }

    function drehen() {
      var gruppen = Array.prototype.slice.call(liste.querySelectorAll(".jahrgang")).reverse();
      gruppen.forEach(function (g) {
        liste.appendChild(g);
        var ol = g.querySelector(".register");
        Array.prototype.slice.call(ol.children).reverse().forEach(function (li) { ol.appendChild(li); });
      });
    }

    feld.addEventListener("input", anwenden);
    themaKnoepfe.forEach(function (k) {
      k.addEventListener("click", function () {
        thema = k.getAttribute("data-thema");
        themaTitel = k.getAttribute("data-titel") || "";
        themaKnoepfe.forEach(function (x) { x.setAttribute("aria-pressed", x === k ? "true" : "false"); });
        anwenden();
      });
    });
    folgeKnoepfe.forEach(function (k) {
      k.addEventListener("click", function () {
        var ziel = k.getAttribute("data-reihenfolge");
        if (ziel === reihenfolge) return;
        reihenfolge = ziel;
        folgeKnoepfe.forEach(function (x) { x.setAttribute("aria-pressed", x === k ? "true" : "false"); });
        drehen();
      });
    });
  }
})();
