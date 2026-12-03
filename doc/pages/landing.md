# Strona startowa, logowanie, rejestracja, demo

- **Adresy:** `/` (strona startowa z logowaniem), `/register/`, `/demo-login/`, `/accounts/...` (allauth: Google, reset hasła)
- **Widoki:** allauth `LoginView` z szablonem `login.html`, `register_view`, `demo_login_view`
- **Szablony:** `base_landing.html` (układ), `login.html`, `register.html`, `account/*.html`
- **CSS:** `pages/landing.css`, `components.css` (tło)
- **JS:** `landing.js` (przewijana historia), `core.js` (animowane tło), `cookie_banner.js`

## Po co

Wyjaśnić w kilka sekund, co robi aplikacja, i wpuścić: logowanie, założenie konta albo demo bez konta.

## Układ (`base_landing.html`)

- **Lewy panel** (stały): „IKE Tracker”, formularz logowania (e-mail + hasło, „Log in”), „Sign in with Google”, „Try DEMO”, „Don't have an account? Sign up” (→ `/register/`).
- **Prawy panel** (przewijany): historia w sekcjach `.story-section`:
  1. hero „See what your investments really return.”
  2. sekcje z animacją przewijaną (`canvas.inline-scrub-canvas`, klatki `.webp` z `static/img/story/frames_*_webp`, liczba klatek w `data-frames`): ogólny widok, import, szczegóły aktywa, aktywa, podsumowanie, historia transakcji, portfele, telefon;
  3. zakończenie „Try it on a real portfolio” z zachętą do demo („Open the demo, based on a real XTB account and real market prices, or create your own account on the left.”).
- Tło: animowane linie wykresów na canvasie (`#bg-chart-canvas`).

## Rejestracja

`/register/` (`CustomUserCreationForm`): username, e-mail, hasło. Po rejestracji tworzy portfel „My IKE” (typ IKE) i loguje. E-mail, który już istnieje (bez względu na wielkość liter), jest odrzucany.

## Demo

`/demo-login/`: uruchamia `reset_demo` (świeże dane) i loguje wspólne konto `demo_user` bez hasła. Opis danych: [architecture.md → Konto demo](../architecture.md#konto-demo--managementcommandsreset_demopy). Wszyscy odwiedzający dzielą jedno konto, więc zmiany jednej osoby znikają przy następnym wejściu kogokolwiek.

## Styl

Ten sam Ledger Night co aplikacja, ale sekcje historii i klatki animacji pokazują jeszcze stary wygląd aplikacji (osobny redesign, nie ruszany w odświeżeniu).

## Znane problemy

- **B8:** `/accounts/signup/` pokazuje formularz allauth bez pola username, ale wysyła go do `/register/`, który username wymaga → błąd. Link w aplikacji prowadzi do `/register/` (działa).
- Strona startowa jest ciężka (setki klatek `.webp`); `PLAN_POPRAWKI.md` krok 6 to „lżejsza strona startowa”.
