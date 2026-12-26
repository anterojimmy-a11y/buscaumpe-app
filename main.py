import json
import os
import threading
import urllib.parse
import urllib.request
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

FIREBASE_URL = "https://buscaumpe-default-rtdb.firebaseio.com"

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anuncios_local.json")

ANUNCIOS_DEMO = [
    {
        "titulo": "Tênis Corrida Nike",
        "pe": "ESQUERDO",
        "tamanho": "41",
        "tipo": "DOACAO",
        "preco": 0.0,
        "cidade": "Manaus - AM",
        "whatsapp": "5592999999999",
    },
    {
        "titulo": "Sapato Social Couro",
        "pe": "DIREITO",
        "tamanho": "40",
        "tipo": "VENDA",
        "preco": 45.0,
        "cidade": "Manaus - AM",
        "whatsapp": "5592988888888",
    },
]


def carregar_anuncios_locais():
    if not os.path.exists(DB_PATH):
        salvar_anuncios_locais(ANUNCIOS_DEMO)
        return list(ANUNCIOS_DEMO)
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            dados = json.load(f)
            return dados if isinstance(dados, list) else list(ANUNCIOS_DEMO)
    except Exception:
        return list(ANUNCIOS_DEMO)


def salvar_anuncios_locais(lista):
    try:
        with open(DB_PATH, "w", encoding="utf-8") as f:
            json.dump(lista, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def nuvem_ativa():
    return bool(FIREBASE_URL and FIREBASE_URL.startswith("https://"))


def buscar_anuncios_nuvem(timeout=8):
    url = f"{FIREBASE_URL.rstrip('/')}/anuncios.json"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        data = json.loads(raw) if raw else None
    if not isinstance(data, dict):
        return []
    itens = []
    for chave, valor in data.items():
        if isinstance(valor, dict):
            item = dict(valor)
            item["_id"] = chave
            itens.append(item)
    itens.reverse()
    return itens


def enviar_anuncio_nuvem(item, timeout=8):
    url = f"{FIREBASE_URL.rstrip('/')}/anuncios.json"
    payload = json.dumps(item, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def montar_link_wa(item):
    numero = "".join(c for c in str(item.get("whatsapp", "")) if c.isdigit())
    if len(numero) in (10, 11):
        numero = "55" + numero
    msg = (
        f"Olá! Vi seu anúncio no BuscaUmpe: {item['titulo']} "
        f"(Pé {item['pe']}, tam. {item['tamanho']})."
    )
    return f"https://wa.me/{numero}?text={urllib.parse.quote(msg)}"


def abrir_url(url):
    if platform == "android":
        try:
            from android.content import Intent
            from android.net import Uri
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            PythonActivity.mActivity.startActivity(intent)
            return True
        except Exception:
            pass
    import webbrowser
    return webbrowser.open(url)


class CartaoAnuncio(BoxLayout):
    def __init__(self, item, on_status, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=212,
            padding=16,
            spacing=12,
            **kwargs,
        )
        self.on_status = on_status

        with self.canvas.before:
            Color(1, 1, 1, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[14])
        self.bind(pos=self._atualizar_bg, size=self._atualizar_bg)

        valor = "DOAÇÃO (Grátis)" if item["tipo"] == "DOACAO" else f"R$ {float(item['preco']):.2f}"
        titulo_lbl = Label(
            text=f"[b]{item['titulo']}[/b]  •  Pé {item['pe']}  •  Tam {item['tamanho']}",
            markup=True,
            font_size="17sp",
            color=(0.1, 0.14, 0.13, 1),
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=44,
        )
        titulo_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        meta_lbl = Label(
            text=f"{valor}  |  {item.get('cidade', 'Manaus - AM')}",
            font_size="15sp",
            color=(0.07, 0.52, 0.36, 1) if item["tipo"] == "DOACAO" else (0.3, 0.3, 0.3, 1),
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=34,
        )
        meta_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))

        btn_wa = Button(
            text="Falar no WhatsApp",
            size_hint_y=None,
            height=68,
            font_size="18sp",
            bold=True,
            background_normal="",
            background_color=(0.07, 0.52, 0.36, 1),
        )
        link = montar_link_wa(item)
        btn_wa.bind(on_press=lambda *_: self._clicar_wa(link))

        self.add_widget(titulo_lbl)
        self.add_widget(meta_lbl)
        self.add_widget(btn_wa)

    def _atualizar_bg(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size

    def _clicar_wa(self, link):
        ok = abrir_url(link)
        self.on_status("A abrir WhatsApp..." if ok else f"Link: {link[:55]}...")


class BuscaUmpeShell(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        with self.canvas.before:
            Color(0.93, 0.95, 0.94, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[0])
        self.bind(pos=self._atualizar_bg, size=self._atualizar_bg)

        self.anuncios = carregar_anuncios_locais()
        self.aba_atual = "inicio"

        self.topo = Label(
            text="BuscaUmpe — Início",
            color=(0.06, 0.35, 0.25, 1),
            bold=True,
            font_size="22sp",
            size_hint_y=None,
            height=56,
        )
        self.add_widget(self.topo)

        self.status_lbl = Label(
            text="Pronto (modo local).",
            color=(0.2, 0.25, 0.23, 1),
            font_size="14sp",
            size_hint_y=None,
            height=32,
        )
        self.add_widget(self.status_lbl)

        self.conteudo = BoxLayout(orientation="vertical", padding=[14, 6, 14, 8], spacing=12)
        self.add_widget(self.conteudo)

        self.nav = BoxLayout(size_hint_y=None, height=78, padding=[6, 6, 6, 8], spacing=4)
        with self.nav.canvas.before:
            Color(1, 1, 1, 1)
            self._nav_bg = RoundedRectangle(pos=self.nav.pos, size=self.nav.size, radius=[0])
        self.nav.bind(pos=self._atualizar_nav_bg, size=self._atualizar_nav_bg)

        self.botoes_nav = {}
        defs = [
            ("inicio", "Início"),
            ("explorar", "Explorar"),
            ("anunciar", "+ Anunciar"),
            ("chat", "Chat"),
            ("conta", "Conta"),
        ]
        for chave, texto in defs:
            btn = Button(
                text=texto,
                font_size="13sp",
                bold=True,
                background_normal="",
            )
            btn.bind(on_press=lambda _, k=chave: self.mudar_aba(k))
            self.botoes_nav[chave] = btn
            self.nav.add_widget(btn)

        self.add_widget(self.nav)

        # Campos de filtro (usados em Explorar)
        self.filtro_pe = Spinner(
            text="TODOS",
            values=["TODOS", "ESQUERDO", "DIREITO"],
            size_hint_y=None,
            height=62,
            font_size="16sp",
        )
        self.input_tam = TextInput(
            hint_text="Tamanho (ex: 41)",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=62,
            font_size="16sp",
            padding=[14, 14],
        )
        self.filtro_tipo = Spinner(
            text="TODOS",
            values=["TODOS", "DOACAO", "VENDA"],
            size_hint_y=None,
            height=62,
            font_size="16sp",
        )

        # Campos de cadastro (usados em Anunciar)
        self.titulo_in = TextInput(
            hint_text="Modelo (ex: Adidas)",
            multiline=False,
            size_hint_y=None,
            height=64,
            font_size="16sp",
            padding=[14, 14],
        )
        self.pe_in = Spinner(
            text="ESQUERDO",
            values=["ESQUERDO", "DIREITO"],
            size_hint_y=None,
            height=62,
            font_size="16sp",
        )
        self.tam_in = TextInput(
            hint_text="Tamanho (ex: 40)",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=64,
            font_size="16sp",
            padding=[14, 14],
        )
        self.tipo_in = Spinner(
            text="DOACAO",
            values=["DOACAO", "VENDA"],
            size_hint_y=None,
            height=62,
            font_size="16sp",
        )
        self.preco_in = TextInput(
            hint_text="Preço em R$ (se venda)",
            multiline=False,
            input_filter="float",
            size_hint_y=None,
            height=64,
            font_size="16sp",
            padding=[14, 14],
        )
        self.wa_in = TextInput(
            hint_text="WhatsApp (DDD + número)",
            multiline=False,
            input_filter="int",
            size_hint_y=None,
            height=64,
            font_size="16sp",
            padding=[14, 14],
        )

        self.mudar_aba("inicio")
        # if nuvem_ativa():
        #     self.sincronizar_nuvem()

    def _atualizar_bg(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size

    def _atualizar_nav_bg(self, *_):
        self._nav_bg.pos = self.nav.pos
        self._nav_bg.size = self.nav.size

    def _estilo_nav(self):
        for chave, btn in self.botoes_nav.items():
            ativa = chave == self.aba_atual
            btn.background_color = (0.36, 0.14, 0.78, 1) if ativa else (0.93, 0.94, 0.95, 1)
            btn.color = (1, 1, 1, 1) if ativa else (0.15, 0.17, 0.18, 1)

    def mudar_aba(self, chave):
        self.aba_atual = chave
        self._estilo_nav()
        self.conteudo.clear_widgets()

        if chave == "inicio":
            self.topo.text = "BuscaUmpe — Início"
            btn_sync = Button(
                text="Atualizar nuvem",
                size_hint_y=None,
                height=64,
                font_size="17sp",
                bold=True,
                background_normal="",
                background_color=(0.12, 0.38, 0.58, 1),
            )
            btn_sync.bind(on_press=lambda *_: self.sincronizar_nuvem())
            self.conteudo.add_widget(btn_sync)
            self._adicionar_lista_scroll(self.anuncios)

        elif chave == "explorar":
            self.topo.text = "BuscaUmpe — Explorar"
            linha = BoxLayout(size_hint_y=None, height=62, spacing=8)
            linha.add_widget(self.filtro_pe)
            linha.add_widget(self.filtro_tipo)
            self.conteudo.add_widget(linha)
            self.conteudo.add_widget(self.input_tam)

            btn_filtrar = Button(
                text="Aplicar filtros",
                size_hint_y=None,
                height=64,
                font_size="17sp",
                bold=True,
                background_normal="",
                background_color=(0.36, 0.14, 0.78, 1),
            )
            btn_filtrar.bind(on_press=lambda *_: self.mudar_aba("explorar"))
            self.conteudo.add_widget(btn_filtrar)

            pe_sel = self.filtro_pe.text
            tipo_sel = self.filtro_tipo.text
            tam_sel = self.input_tam.text.strip()
            itens = [
                a for a in self.anuncios
                if (pe_sel == "TODOS" or a["pe"] == pe_sel)
                and (tipo_sel == "TODOS" or a.get("tipo") == tipo_sel)
                and (not tam_sel or str(a["tamanho"]) == tam_sel)
            ]
            self._adicionar_lista_scroll(itens)

        elif chave == "anunciar":
            self.topo.text = "BuscaUmpe — Anunciar"
            scroll = ScrollView()
            form = BoxLayout(orientation="vertical", size_hint_y=None, spacing=10)
            form.bind(minimum_height=form.setter("height"))

            form.add_widget(self.titulo_in)
            form.add_widget(self.pe_in)
            form.add_widget(self.tam_in)
            form.add_widget(self.tipo_in)
            form.add_widget(self.preco_in)
            form.add_widget(self.wa_in)

            btn_add = Button(
                text="Publicar anúncio",
                size_hint_y=None,
                height=72,
                font_size="18sp",
                bold=True,
                background_normal="",
                background_color=(0.07, 0.52, 0.36, 1),
            )
            btn_add.bind(on_press=self.adicionar_anuncio)
            form.add_widget(btn_add)

            scroll.add_widget(form)
            self.conteudo.add_widget(scroll)

        elif chave == "chat":
            self.topo.text = "BuscaUmpe — Chat"
            aviso = Label(
                text=(
                    "Conversas diretas pelo WhatsApp.\n"
                    "Toque em 'Falar no WhatsApp' em qualquer anúncio."
                ),
                color=(0.15, 0.18, 0.17, 1),
                font_size="17sp",
                halign="center",
            )
            self.conteudo.add_widget(aviso)

        elif chave == "conta":
            self.topo.text = "BuscaUmpe — Conta"
            info = Label(
                text=(
                    f"Cidade padrão: Manaus - AM\n"
                    f"Anúncios locais: {len(self.anuncios)}\n"
                    f"Nuvem: {'Ativa' if nuvem_ativa() else 'Desligada'}"
                ),
                color=(0.15, 0.18, 0.17, 1),
                font_size="17sp",
                halign="center",
            )
            self.conteudo.add_widget(info)

    def _adicionar_lista_scroll(self, itens):
        scroll = ScrollView()
        lista = BoxLayout(orientation="vertical", size_hint_y=None, spacing=14)
        lista.bind(minimum_height=lista.setter("height"))
        if not itens:
            lista.add_widget(
                Label(text="Nenhum calçado encontrado.", color=(0.3, 0.3, 0.3, 1), size_hint_y=None, height=64)
            )
        else:
            for item in itens:
                lista.add_widget(CartaoAnuncio(item, lambda msg: setattr(self.status_lbl, "text", msg)))
        scroll.add_widget(lista)
        self.conteudo.add_widget(scroll)

    def sincronizar_nuvem(self):
        if not nuvem_ativa():
            self.status_lbl.text = "Configure FIREBASE_URL para sincronizar."
            return
        self.status_lbl.text = "A sincronizar com a nuvem..."

        def worker():
            try:
                remotos = buscar_anuncios_nuvem()
                Clock.schedule_once(lambda *_: self._aplicar_remotos(remotos), 0)
            except Exception:
                Clock.schedule_once(
                    lambda *_: setattr(self.status_lbl, "text", "Sem rede: a mostrar cache local."),
                    0,
                )

        threading.Thread(target=worker, daemon=True).start()

    def _aplicar_remotos(self, remotos):
        if remotos:
            self.anuncios = remotos
            salvar_anuncios_locais(self.anuncios)
            self.status_lbl.text = f"Sincronizado ({len(remotos)} anúncios)."
        else:
            self.status_lbl.text = "Nuvem vazia (a mostrar local)."
        if self.aba_atual in ("inicio", "explorar"):
            self.mudar_aba(self.aba_atual)

    def adicionar_anuncio(self, *_):
        titulo = self.titulo_in.text.strip()
        tam = self.tam_in.text.strip()
        wa = "".join(c for c in self.wa_in.text if c.isdigit())
        if not titulo or not tam or len(wa) < 10:
            self.status_lbl.text = "Preencha modelo, tamanho e WhatsApp (com DDD)."
            return

        tipo = self.tipo_in.text
        try:
            preco = 0.0 if tipo == "DOACAO" else float((self.preco_in.text or "0").replace(",", "."))
        except ValueError:
            preco = 0.0

        novo = {
            "titulo": titulo,
            "pe": self.pe_in.text,
            "tamanho": tam,
            "tipo": tipo,
            "preco": preco,
            "cidade": "Manaus - AM",
            "whatsapp": wa,
        }

        self.anuncios.insert(0, novo)
        salvar_anuncios_locais(self.anuncios)
        self.titulo_in.text = ""
        self.tam_in.text = ""
        self.preco_in.text = ""
        self.wa_in.text = ""

        if not nuvem_ativa():
            self.status_lbl.text = "Anúncio guardado localmente!"
            self.mudar_aba("inicio")
            return

        self.status_lbl.text = "A publicar na nuvem..."

        def worker():
            try:
                enviar_anuncio_nuvem(novo)
                remotos = buscar_anuncios_nuvem()
                Clock.schedule_once(lambda *_: self._aplicar_remotos(remotos), 0)
            except Exception:
                Clock.schedule_once(
                    lambda *_: setattr(self.status_lbl, "text", "Guardado local; falha ao enviar à nuvem."),
                    0,
                )

        threading.Thread(target=worker, daemon=True).start()
        self.mudar_aba("inicio")


class BuscaUmpeApp(App):
    def build(self):
        return BuscaUmpeShell()


if __name__ == "__main__":
    BuscaUmpeApp().run()
