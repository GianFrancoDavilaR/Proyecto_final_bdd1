function initAutocomplete() {
    const input = document.getElementById("buscar");
    const lista = document.getElementById("resultados");

    input.addEventListener("keyup", async () => {
        const q = input.value.trim();
        if (q.length < 2) {
            lista.innerHTML = "";
            return;
        }

        const res = await fetch("/buscar_clientes?q=" + q);
        const data = await res.json();

        lista.innerHTML = "";
        data.forEach(cli => {
            const li = document.createElement("li");
            li.innerHTML = `<a href="/dashboard/${cli.id_cliente}">${cli.nombre}</a>`;
            lista.appendChild(li);
        });
    });
}
function initAutocompleteClientes() {
    const input = document.getElementById("buscar");
    const lista = document.getElementById("resultados");
    if (!input || !lista) return;

    input.addEventListener("keyup", async () => {
        const q = input.value.trim();
        if (q.length < 2) {
            lista.innerHTML = "";
            return;
        }

        const res = await fetch("/buscar_clientes?q=" + encodeURIComponent(q));
        const data = await res.json();

        lista.innerHTML = "";
        data.forEach(cli => {
            const li = document.createElement("li");
            li.innerHTML = `<a href="/dashboard/${cli.id_cliente}">${cli.nombre}</a>`;
            lista.appendChild(li);
        });
    });
}

function initAutocompleteCuentas() {
    const input = document.getElementById("cuenta-destino");
    const lista = document.getElementById("sugerencias-cuentas");
    if (!input || !lista) return;

    input.addEventListener("keyup", async () => {
        const q = input.value.trim();
        if (q.length < 4) {      // recién busca desde 4 dígitos
            lista.innerHTML = "";
            return;
        }

        const res = await fetch("/buscar_cuentas?q=" + encodeURIComponent(q));
        const data = await res.json();

        lista.innerHTML = "";
        data.forEach(c => {
            const li = document.createElement("li");
            li.textContent = c.numero_cuenta;
            li.style.cursor = "pointer";
            li.onclick = () => {
                input.value = c.numero_cuenta;
                lista.innerHTML = "";
            };
            lista.appendChild(li);
        });
    });
}

window.addEventListener("DOMContentLoaded", () => {
    initAutocompleteClientes();
    initAutocompleteCuentas();
});

function initAutocompleteClientes() {
    const input = document.getElementById("buscar");
    const lista = document.getElementById("resultados");

    if (!input || !lista) return;

    input.addEventListener("keyup", async () => {
        const q = input.value.trim();

        if (q.length < 2) {
            lista.innerHTML = "";
            return;
        }

        const res = await fetch("/buscar_clientes?q=" + encodeURIComponent(q));
        const data = await res.json();

        lista.innerHTML = "";

        if (data.length === 0) {
            const li = document.createElement("li");
            li.textContent = "Sin resultados";
            li.style.color = "#666";
            lista.appendChild(li);
        }

        data.forEach(cli => {
            const li = document.createElement("li");
            li.textContent = cli.nombre;
            li.onclick = () => {
                window.location.href = `/dashboard/${cli.id_cliente}`;
            };
            lista.appendChild(li);
        });
    });
}

window.addEventListener("DOMContentLoaded", () => {
    initAutocompleteClientes();
});
function initAutocompleteClientes() {
    const input = document.getElementById("buscar");
    const lista = document.getElementById("resultados");

    if (!input || !lista) return;

    input.addEventListener("keyup", async () => {
        const q = input.value.trim();

        if (q.length < 2) {
            lista.innerHTML = "";
            return;
        }

        const res = await fetch("/buscar_clientes?q=" + encodeURIComponent(q));
        const data = await res.json();

        lista.innerHTML = "";

        if (data.length === 0) {
            const li = document.createElement("li");
            li.textContent = "Sin resultados";
            li.style.color = "#666";
            lista.appendChild(li);
            return;
        }

        data.forEach(cli => {
            const li = document.createElement("li");
            li.textContent = `${cli.nombre} — DNI ${cli.dni_ce}`;
            li.onclick = () => {
                window.location.href = `/dashboard/${cli.id_cliente}`;
            };
            lista.appendChild(li);
        });
    });
}
