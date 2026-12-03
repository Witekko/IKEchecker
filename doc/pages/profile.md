# Profil i konto

- **Adres:** `/profile/`; strony konta allauth pod `/accounts/...` (zmiana/ustawienie hasła, reset hasła, połączenie z Google)
- **Widok:** `profile_view`; allauth (szablony w `templates/account/`)
- **Szablon:** `profile.html`, `account/*.html`
- **Formularz:** `forms.UserProfileForm`

## Po co

Nazwa wyświetlana, e-mail, hasło i logowanie przez Google.

## Co jest na stronie

1. **Profile Information:** e-mail (tylko do odczytu, służy do logowania), Display Name (username) — zapis formularzem.
2. **Security & Password:** połączeni dostawcy (Google), „Change Password” (gdy hasło jest ustawione) albo „Set Password” (konto założone przez Google) — linki do stron allauth.

## Zasady

- Logowanie e-mailem (`ACCOUNT_LOGIN_METHODS = {'email'}`), e-mail unikalny, bez weryfikacji e-maila. E-maile trzymane małymi literami (migracja 0015 ujednoliciła stare konta).
- Google: konto zakładane automatycznie i łączone z istniejącym po tym samym e-mailu (`SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT`).
- Rejestracja (`/register/`) odrzuca e-mail, który już istnieje, bez względu na wielkość liter (`AccountTakeoverProtectionTests`).

## Styl

Stary wygląd (`bg-dark`, `border-secondary`, nagłówki `h5`, ikony Font Awesome); do przeniesienia na `.card` / `.section-title` przy okazji.
