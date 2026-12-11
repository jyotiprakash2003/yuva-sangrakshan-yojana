// v7 web scam checker: POST the pasted text to /api/check and show the verdict. Nothing is stored.
(function () {
  "use strict";
  var form = document.getElementById("ck-form");
  var text = document.getElementById("ck-text");
  var submit = document.getElementById("ck-submit");
  var errorBox = document.getElementById("ck-error");
  var result = document.getElementById("ck-result");
  var stamp = document.getElementById("ck-stamp");
  var reasons = document.getElementById("ck-reasons");
  var advice = document.getElementById("ck-advice");
  var wa = document.getElementById("ck-wa");
  var copyBtn = document.getElementById("ck-copy");
  var again = document.getElementById("ck-again");

  var PAGE = location.origin + "/check";
  var SHARE_TEXT = "Before paying any job 'registration fee', check the message here (free, nothing is stored): " + PAGE;
  wa.href = "https://wa.me/?text=" + encodeURIComponent(SHARE_TEXT);

  var VERDICT = {
    high: { label: "High risk", cls: "ck-high", advice: "This looks like a job scam. Don't pay anything and don't share OTPs or bank details. Report it at cybercrime.gov.in or call 1930." },
    caution: { label: "Be careful", cls: "ck-caution", advice: "Some warning signs. Check the company on its official website and apply only through official links before you share anything." },
    none: { label: "No warning signs", cls: "ck-none", advice: "No common scam patterns found. That isn't proof the job is real: never pay to apply, and verify the company yourself." }
  };

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.hidden = !msg;
  }

  function render(data) {
    var v = VERDICT[data.risk] || VERDICT.none;
    stamp.innerHTML = "";
    var s = document.createElement("span");
    s.className = "ck-stamp ck-press " + v.cls;
    var inner = document.createElement("span");
    inner.textContent = v.label;
    s.appendChild(inner);
    stamp.appendChild(s);
    reasons.innerHTML = "";
    (data.reasons || []).forEach(function (r) {
      var li = document.createElement("li");
      li.textContent = r;
      reasons.appendChild(li);
    });
    reasons.hidden = !(data.reasons && data.reasons.length);
    advice.className = "ck-advice " + (data.risk || "none");
    advice.textContent = v.advice;
    result.hidden = false;
    result.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    showError("");
    var value = (text.value || "").trim();
    if (value.length < 20) {
      showError("Paste the whole job message, not just a word or two.");
      return;
    }
    submit.disabled = true;
    submit.textContent = "Checking…";
    fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: value.slice(0, 8000) })
    })
      .then(function (r) {
        return r.json().then(function (j) {
          if (!r.ok) throw new Error(j.error || "Something went wrong. Try again.");
          return j;
        });
      })
      .then(render)
      .catch(function (err) {
        showError(err.message || "Couldn't check right now. Try again in a minute.");
      })
      .finally(function () {
        submit.disabled = false;
        submit.textContent = "Check this job";
      });
  });

  copyBtn.addEventListener("click", function () {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(PAGE).then(function () {
      copyBtn.textContent = "Link copied";
      setTimeout(function () { copyBtn.textContent = "Copy link"; }, 1500);
    });
  });

  again.addEventListener("click", function () {
    text.value = "";
    result.hidden = true;
    text.focus();
  });
})();
