// hello.js: the one-time page after an install or update. It proves the helper can reach Print Dammit, or says what to do.
api("/api/jobs").then(() => "It works. This computer is linked to your Print Dammit.", e => e.message).then(t => { document.getElementById("ok").textContent = t; });
