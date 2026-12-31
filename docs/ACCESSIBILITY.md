# Accessibilité

Objectif : WCAG 2.2 niveau AA, plus des cibles de 44 px (critère 2.5.5, niveau AAA).

## Vérifications automatiques (CI)

| Vérification                                          | Outil                           | Fichier                                            |
| ----------------------------------------------------- | ------------------------------- | -------------------------------------------------- |
| Contraste AA des couleurs, dans les deux thèmes       | Calcul WCAG sur les tokens      | `src/styles/tokens.test.ts`                        |
| Règles WCAG A/AA (noms, rôles, ARIA, labels…)         | axe-core                        | `RootLayout.test.tsx`, `DesignSystemPage.test.tsx` |
| Lien d'évitement, page active, focus après navigation | Testing Library                 | `RootLayout.test.tsx`                              |
| Piège de focus, Échap, retour du focus de la modale   | Testing Library                 | `Modal.test.tsx`                                   |
| Annonce des toasts, pause, erreurs persistantes       | Testing Library                 | `ToastProvider.test.tsx`                           |
| Labels, aides et erreurs des champs                   | Testing Library                 | `Input.test.tsx`                                   |
| Délai d'inactivité ajustable (WCAG 2.2.1)             | Testing Library, faux minuteurs | `IdleSessionManager.test.tsx`                      |

## Vérifications manuelles

À refaire avant chaque démonstration, dans les deux thèmes.

| Vérification               | Méthode                                                                          | Résultat attendu                                                                 |
| -------------------------- | -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Lien d'évitement           | Tab au chargement, puis Entrée, puis Tab                                         | Le focus passe directement au contenu                                            |
| Navigation au clavier      | Parcourir toute l'interface avec Tab et Maj+Tab                                  | Tout est atteignable, focus toujours visible, ordre logique                      |
| Cibles de 44 px            | Script de la console (ci-dessous)                                                | Aucun élément listé, hors liens dans du texte                                    |
| Audit Lighthouse           | F12, onglet Lighthouse, catégorie Accessibilité                                  | Score de 100                                                                     |
| Lecteur d'écran            | NVDA : navigation, modale, toasts                                                | Titres, pages actives, fenêtres et notifications annoncés                        |
| Zoom à 200 %               | Ctrl + molette                                                                   | Pas de texte coupé, pas de défilement horizontal                                 |
| Mobile                     | Mode appareil de F12, 390 px de large                                            | Barre du bas utilisable, contenu jamais caché                                    |
| Animations réduites        | Paramètres Windows, Accessibilité, Effets visuels, Effets d'animation désactivés | Aucune animation                                                                 |
| Formulaire d'inscription   | Envoi vide, puis correction au clavier                                           | Focus sur le premier champ en erreur, erreurs annoncées sous chaque champ        |
| Mot de passe               | Bouton afficher/masquer au clavier, saisie                                       | État du bouton annoncé, force annoncée en mots                                   |
| Vérification de l'e-mail   | Résultat de la confirmation                                                      | Focus sur le nouveau titre, action adaptée au cas                                |
| Formulaire de connexion    | Envoi vide, échec, blocage, au clavier                                           | Focus sur le champ à corriger, messages annoncés, aucun champ désigné comme faux |
| Avertissement d'inactivité | Durées courtes en développement, NVDA                                            | Titre et délai annoncés, Échap et « Rester connecté » prolongent la session      |

### Script de vérification des cibles

À coller dans la console du navigateur (F12, onglet Console) :

    [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])')]
      .map((el) => ({ el, box: el.getBoundingClientRect() }))
      .filter(({ box }) => box.width > 1 && (box.width < 44 || box.height < 44))
      .map(({ el, box }) => [el, Math.round(box.width), Math.round(box.height)]);

Les éléments de 1 px de large sont exclus : ce sont les champs masqués du sélecteur de
thème, dont la cible réelle est le label de 44 px. Les liens placés dans une phrase
sont exemptés par la WCAG (critère 2.5.5).

## Casiers et cours (S7)

### Distinguer les casiers sans la couleur

- Chaque casier affiche toujours son **nom** et une **icône**. La couleur n'est qu'un bandeau et un fond d'icône.
- Toutes les couleurs de la palette atteignent au moins 4,5:1 avec le texte blanc (ADR-021).
- Dans le formulaire, la couleur choisie porte une **coche** et l'icône choisie est **remplie**. Un aperçu montre le casier final.

### Formulaire de création

- Le nom est un champ avec libellé visible. Les erreurs (nom vide, nom déjà utilisé) s'affichent sous le champ, qui reprend le focus.
- Couleurs et icônes : boutons radio natifs dans un `<fieldset>` avec sa `<legend>` (« Couleur », « Icône »). Navigation aux **flèches**, annonce du libellé (« Indigo, bouton radio, 1 sur 12 »), focus visible sur le libellé.
- Toutes les cibles font au moins 44 × 44 px.

### Dépôt d'un cours

- Vrai `<input type="file">`, atteignable au Tab et ouvert avec Entrée ou Espace. Son nom accessible est « Ajouter un cours (PDF) ».
- L'aide (« PDF uniquement, 10 Mo maximum. ») et l'erreur éventuelle sont reliées au champ par `aria-describedby` : elles sont lues quand on arrive sur le bouton.
- L'envoi est annoncé dans une zone `role="status"` **présente en permanence**, même vide. Un lecteur d'écran n'annonce que les changements dans une zone qui existait déjà.
- La fin de l'envoi est confirmée par un toast.

### Noms accessibles complets

- Une carte de casier est un seul lien : « Mathématiques 3 cours ».
- Les actions d'un cours portent son titre : « Ouvrir Suites numériques (nouvel onglet) », « Télécharger Suites numériques ». Avec dix cours, la liste des liens reste compréhensible.
- **Règle JSX** : une espace qui compte entre deux éléments s'écrit `{" "}`. Une espace en début de texte, suivie d'un retour à la ligne ajouté par Prettier, est supprimée, et le nom accessible devient « OuvrirSuites ». Les tests vérifient les noms exacts.

### Nouvel onglet

- L'ouverture d'un cours dans un nouvel onglet est annoncée par le texte (« nouvel onglet ») et montrée par une icône de lien externe.
- Les liens ont `rel="noopener noreferrer"`.

### Titres et focus

- La page d'un casier a toujours un `<h1>` (« Casier » pendant le chargement, puis le nom du casier, ou « Casier introuvable »). La mise en page déplace le focus sur ce titre à chaque navigation.
- Un casier inexistant, ou appartenant à un autre élève, affiche « Casier introuvable » avec un lien de retour.

### Tests automatiques

- axe (WCAG A/AA) sur la liste des casiers, le formulaire avec une erreur affichée et la page d'un casier avec ses cours.
- Navigation aux flèches dans les groupes de couleurs et d'icônes.
- Description accessible du champ de dépôt (aide et erreur).

## Fiches de révision (S8)

### Éditeur

- La zone d'écriture (`contenteditable`) a `role="textbox"`, `aria-multiline="true"` et `aria-labelledby` vers le libellé visible « Contenu de la fiche » (un `<label>` ne peut pas viser une zone `contenteditable`).
- Un texte d'aide, relié par `aria-describedby`, donne les raccourcis : Ctrl+B, Ctrl+I, Ctrl+U, et Tab / Maj+Tab dans les listes. Une erreur de contenu y est ajoutée quand elle apparaît.
- Le titre de la fiche est un champ classique avec libellé, validé avant l'envoi ; en cas d'erreur, le focus y revient.

### Barre d'outils

- `role="toolbar"`, nommée « Mise en forme », reliée à la zone d'écriture par `aria-controls`.
- **Un seul arrêt de tabulation** (tabindex itinérant) : les flèches, Début et Fin naviguent entre les boutons.
- Chaque bouton a un nom (« Gras », « Titre », « Liste à puces »…). Les boutons à bascule exposent leur état par `aria-pressed`, et à l'écran par un fond plein, pas seulement par une teinte.
- Annuler et Rétablir utilisent `aria-disabled` plutôt que `disabled`, pour rester atteignables au clavier.
- Toutes les cibles font 44 × 44 px.

### Confirmations

- La ligne d'état d'enregistrement est en `role="status"`, présente en permanence : chaque changement est annoncé.
- Les fenêtres « Supprimer cette fiche ? » et « Quitter sans enregistrer ? » utilisent la `Modal` de la S3 : `<dialog>` natif, titre et description reliés, piège du focus, Échap pour fermer, retour du focus au bouton d'origine.

### Lecture d'une fiche

- La fiche est un `<article>`. Son titre est le `h1`, et les `h2` et `h3` du contenu se placent dessous : la hiérarchie reste correcte.
- Les liens d'une fiche dans la page du casier portent le titre et la date de modification : « Suites numériques : l'essentiel Modifiée le 20 novembre 2026 ».
- Les fiches et les cours ont des icônes différentes (carnet et document), en plus de leurs titres de section.

## Génération de fiches par l'IA (S9)

### Bouton de génération

Un bouton par cours prêt. Son nom accessible inclut le titre du cours (« Générer une fiche à partir de Suites numériques ») : avec plusieurs cours, la liste des boutons reste compréhensible au lecteur d'écran. L'icône est décorative (`aria-hidden`).

### Fenêtre de confirmation

- `Modal` native (`<dialog>`) : nom (« Générer une fiche avec l'IA »), description (le cours concerné), piège du focus, Échap et retour du focus sur le bouton.
- La destination du cours (serveur de Nexus ou prestataire) et le quota restant sont écrits en toutes lettres avant tout envoi.
- Le bouton « Générer la fiche » reste désactivé tant que ces informations ne sont pas chargées, et quand le quota est épuisé. Le message explique pourquoi.

### Progression et résultat

- La génération en cours est annoncée par une région `role="status"`, présente dès que le job existe, pour que l'annonce soit lue.
- Le texte précise que la fenêtre peut être fermée : la génération continue, et un toast annonce la fiche prête.
- Les erreurs (quota, quota impossible à vérifier, échec de la génération) sont des `role="alert"`, rédigées pour l'élève, sans détail technique.

### Cours en échec

La raison de l'échec (« Ce PDF semble être une image scannée… ») est écrite sous le cours : l'état n'est jamais porté par la seule couleur ou par une icône.

### Fiche générée

Un bandeau en texte (« Générée par l'IA à partir de tes cours : vérifie son contenu. ») distingue une fiche générée d'une fiche écrite à la main.

### Tests automatiques

`GenerateSheetButton.test.tsx` : 8 tests, dont un audit axe avec la fenêtre ouverte, le bouton désactivé quand le quota est épuisé ou impossible à vérifier, et l'annonce des erreurs. `PrivacyPolicyPage.test.tsx` vérifie la section sur l'IA. Recette manuelle : clavier seul, mode sombre, largeur de 320 px et zoom à 200 %.

## QCM (S10)

### Génération

- Les cours sont de vraies cases à cocher dans un `<fieldset>` avec sa `<legend>` (« Cours à utiliser ») et une indication du maximum. Au maximum, les cases non cochées sont désactivées.
- Le nombre de questions est un `<select>` natif, avec son `<label>`. Ses options viennent du serveur.
- Destination des cours, quota, progression et erreurs : mêmes règles que pour la fiche (S9). Un échec est annoncé par un toast si la fenêtre a été fermée.

### Passer un QCM

- Une question à la fois. « Question 3 sur 10 » est écrit en texte, et nomme la barre `<progress>` native.
- Les propositions sont de vrais boutons radio dans un `<fieldset>` dont la `<legend>` contient l'énoncé : Tab pour entrer dans le groupe, flèches pour choisir.
- Le focus passe sur l'énoncé (`h2`, `tabIndex={-1}`) à chaque changement de question, pour qu'il soit annoncé.
- La sélection est visible par le bouton radio et le texte en gras, pas seulement par la couleur.
- Terminer avec des questions sans réponse ouvre une confirmation qui en dit le nombre.

### Correction

- Score en texte : « 7 sur 10 (70 % de bonnes réponses) ».
- Chaque question est un `<article>` nommé par son titre. Le verdict est un mot **et** une icône décorative : « Juste », « Faux » ou « Sans réponse ».
- Le lien vers le cours précise le titre, la page et « (nouvel onglet) ».

### Robustesse

Le texte des boutons et des messages qui changent est entouré d'un élément, et le spinner des boutons n'est jamais inséré ni retiré, seulement masqué : la traduction automatique ou une extension ne fait plus planter la page (ADR-039). La page déclare `lang="fr"`.

### Tests automatiques

Audit axe sur la fenêtre de génération, le QCM et la correction. Rôles et noms accessibles vérifiés : groupe nommé par l'énoncé, barre de progression nommée par son texte, articles de correction, liens nommés.
