import httpx
from textual.app import App, ComposeResult
from textual.containers import Container, Vertical, VerticalScroll
from textual.widgets import Header, Footer, Input, Static, Label, Markdown, Rule
from textual.binding import Binding

API_URL = "http://127.0.0.1:8000/rag"


class RagMessage(Vertical):
    def __init__(self, data, is_error=False):
        super().__init__()
        self.data = data
        self.is_error = is_error
        if is_error:
            self.add_class("rag-error")
        else:
            self.add_class("rag-success")

    def compose(self) -> ComposeResult:
        yield Label("🔍 PROCES MYŚLOWY", classes="section-header")
        queries = self.data.get('queries_executed', [])
        routers = self.data.get('router_decisions', [])

        decomp_lines = []
        if queries:
            for i, q in enumerate(queries):
                weights = "{}"
                if i < len(routers):
                    w = routers[i].get('weights', {})
                    weights = f"(ES: {w.get('es', '?')}, Qdrant: {w.get('qdrant', '?')})"
                decomp_lines.append(f"- **{q}** {weights}")
        yield Markdown("\n".join(decomp_lines) if decomp_lines else "Brak dekompozycji.", classes="rag-details")

        yield Rule(line_style="heavy", classes="divider")

        rs = self.data.get('retrieval_stats', {})
        processed = rs.get('processed', 0)
        kept_count = rs.get('kept', 0)
        rejected_count = rs.get('rejected', 0)

        yield Label(f"📊 WERYFIKACJA DOKUMENTÓW (Sprawdzono: {processed})", classes="section-header")

        kept_docs = self.data.get('kept_details', [])
        if kept_docs:
            yield Label(f"ZACHOWANO ({kept_count}):", classes="subsection-header-green")
            kept_lines = []
            for d in kept_docs:
                preview = d.get('preview', 'Brak treści').replace('\n', ' ')
                kept_lines.append(f"- \"{preview}\"")
            yield Markdown("\n".join(kept_lines), classes="rag-details")
        else:
            yield Label("Nie zachowano żadnych dokumentów.", classes="rag-details")

        rejected = self.data.get('rejected_details', [])
        if rejected:
            yield Label(f"ODRZUCONO ({rejected_count}):", classes="subsection-header-red")

            rejected_text_blocks = []
            for r in rejected:
                reason = r.get('reason', 'Nieznany powód')
                preview = r.get('preview', 'Brak treści').replace('\n', ' ')
                block = f"- **Treść:** \"{preview}\"\n    *Powód:* {reason}"
                rejected_text_blocks.append(block)

            yield Markdown("\n\n".join(rejected_text_blocks), classes="rag-details-small")

        yield Rule(line_style="heavy", classes="divider")

        val_status = self.data.get('validation', 'N/A')
        val_icon = "✅" if val_status == "Passed" else ("🔄" if val_status == "Recovered" else "❌")

        yield Label(f"{val_icon} ODPOWIEDŹ (Walidacja: {val_status})", classes="status-header")

        answer_text = self.data.get('answer', 'Brak odpowiedzi')
        yield Markdown(answer_text, classes="rag-content")

        mem = self.data.get('memory', {})
        if mem.get('saved'):
            yield Label(f"ZAPISANO DO PAMIĘCI: {mem.get('reason')}", classes="rag-memory")


class TinyRAGApp(App):
    TITLE = "TinyRAG"

    BINDINGS = [
        Binding("pageup", "scroll_up", "Góra", show=False),
        Binding("pagedown", "scroll_down", "Dół", show=False),
        Binding("home", "scroll_home", "Początek", show=False),
        Binding("end", "scroll_end", "Koniec", show=False)
    ]

    CSS = """
    Screen { background: $background; }
    Header { background: $primary; color: $text; text-style: bold; }
    Footer { background: $surface; }
    
    #chat-list { height: 1fr; margin: 1 2; background: $background; }
    #input-area { height: auto; dock: bottom; padding: 1 2; background: $surface; border-top: solid $primary-darken-2; }
    
    Input { width: 100%; border: tall $primary-darken-1; background: $background; color: $text; padding: 0 1; }
    Input:focus { border: tall $accent; }
    
    .user-msg { background: $surface-lighten-1; color: $accent; text-style: bold; padding: 1 2; margin: 1 0 1 0; border-left: thick $accent; width: 100%; }
    
    RagMessage { background: $surface; padding: 1 2; margin: 0 0 1 0; height: auto; width: 100%; border: round $success; }
    .rag-error { border: round $error; }
    
    .section-header { color: $secondary; text-style: bold; margin-top: 1; width: 100%; }
    .subsection-header-green { color: $success; text-style: bold; margin-top: 1; margin-left: 1; width: 100%; }
    .subsection-header-red { color: $error; text-style: bold; margin-top: 1; margin-left: 1; width: 100%; }
    
    .rag-details { color: $text; margin-left: 2; width: 100%; }
    .rag-details-small { color: $text-muted; margin-left: 2; width: 100%; text-style: dim; }
    
    .status-header { color: $success; text-style: bold; margin-top: 1; width: 100%; }
    .divider { color: $primary-darken-2; margin: 1 0; }
    .rag-content { color: $text; width: 100%; padding: 1 0; text-style: bold; }
    .rag-memory { color: $error; text-style: bold italic; margin-top: 1; padding-top: 1; border-top: dashed $error; width: 100%; }
    
    .loading-msg { color: $warning; text-style: italic; padding: 1 2; margin: 0; width: 100%; }
    .status-bar { background: $success-darken-2; color: $text; padding: 0 2; text-style: bold; margin: 0 1 1 1; width: 100%; }
    """

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield VerticalScroll(id="chat-list")
        with Container(id="input-area"):
            yield Input(placeholder="Zadaj pytanie i naciśnij Enter...")
        yield Footer()

    def on_mount(self):
        self.theme = "dracula"
        self.query_one(Input).focus()
        self.query_one("#chat-list").mount(Static("● System gotowy. Połączony z API.", classes="status-bar"))

    async def on_input_submitted(self, message: Input.Submitted):
        query = message.value
        if not query.strip():
            return
        message.input.value = ""
        chat = self.query_one("#chat-list")
        await chat.mount(Static(f"USER: {query}", classes="user-msg"))
        loader = Static("⏳ Analizuję zapytanie...", classes="loading-msg")
        await chat.mount(loader)
        chat.scroll_end(animate=False)
        self.run_worker(self.send_request(query, loader))

    async def send_request(self, query, loader_widget):
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(API_URL, json={"query": query, "corpus": "small", "mode": "safe"})
            loader_widget.remove()
            chat = self.query_one("#chat-list")
            if response.status_code != 200:
                await chat.mount(Static(f"❌ BŁĄD API: {response.status_code}", classes="rag-memory"))
                return
            res = response.json()
            is_error = res.get('validation') == "Failed"
            await chat.mount(RagMessage(res, is_error=is_error))
            chat.scroll_end(animate=True)
        except Exception as e:
            loader_widget.remove()
            self.query_one("#chat-list").mount(Static(f"❌ BŁĄD: {str(e)}", classes="rag-memory"))

    def action_scroll_up(self):
        self.query_one("#chat-list").scroll_page_up(animate=True)

    def action_scroll_down(self):
        self.query_one("#chat-list").scroll_page_down(animate=True)

    def action_scroll_home(self):
        self.query_one("#chat-list").scroll_home(animate=True)

    def action_scroll_end(self):
        self.query_one("#chat-list").scroll_end(animate=True)


if __name__ == "__main__":
    app = TinyRAGApp()
    app.run()
