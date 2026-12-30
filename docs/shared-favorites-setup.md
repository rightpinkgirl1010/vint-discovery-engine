# One-click shared Saved Finds

## Visitor experience

A visitor clicks a heart once. Attic Radar silently creates a Firebase anonymous session for that browser, writes the change to one shared Firestore document, and updates the Saved Finds view for everyone through a real-time listener. These real-time updates keep every open visitor's Saved Finds view synchronized.

Visitors do **not** need a GitHub account, Google sign-in, email, password, or visible account flow. This is one public shared list, not separate personal lists.

## One-time project setup

The site is static GitHub Pages, so it cannot safely write to a shared database on its own. The project owner must connect one free Firebase project once. The browser uses Firebase's public web-app configuration; no admin key or service-account key is put on the public website.

1. Open the [Firebase console](https://console.firebase.google.com/) and create a project on the **Spark (no-cost)** plan. Do not add a billing account for this setup.
2. In Project settings, add a **Web app**. Copy its Firebase web config values.
3. In **Authentication → Sign-in method**, enable **Anonymous** sign-in. Under Authorized domains, add `rightpinkgirl1010.github.io` if it is not already listed.
4. In **Firestore Database**, create a database in Native mode.
5. Open Firestore **Rules**, replace the editor contents with the complete contents of this repository's `firestore.rules`, then Publish.
6. Edit `firebase-config.js` in this repository and replace `null` with the web config object from step 2. Keep only the public web config fields: `apiKey`, `authDomain`, `projectId`, and `appId`. These identify the web app; **never** paste a service-account JSON key, private key, or Admin SDK credential there.
7. Commit the config change to `main`. The normal Pages workflow publishes both the config and client. No visitor needs to visit GitHub.

Example public config shape (use the actual values from your Firebase project):

```js
window.ATTIC_RADAR_FIREBASE_CONFIG = {
  apiKey: "YOUR_WEB_API_KEY",
  authDomain: "YOUR_PROJECT_ID.firebaseapp.com",
  projectId: "YOUR_PROJECT_ID",
  appId: "YOUR_WEB_APP_ID"
};
```

## Initial saved item migration

On the first successful page visit, the client creates `publicData/sharedFavorites` only if it does not already exist. It seeds that document from `data/favorites.json`. Existing Firestore saves and removals are never overwritten by that seed on later visits.

The document shape is:

```json
{
  "ids": ["listing-id"],
  "updatedAt": "server timestamp"
}
```

## Security and limits

- Firebase Anonymous Authentication runs silently in the visitor's browser. It does not create an email/password account or show a sign-in prompt.
- The rules allow reads only to anonymous app visitors, restrict writes to a one-item add or remove, limit the list to 1,000 IDs, and prohibit deleting the shared document.
- The collection and write API are not exposed as a general-purpose database. Do not add other collections or broaden rules to blanket public read/write.
- Because the list is intentionally shared, any visitor can remove an item from the public list as well as save one. This is a collaborative list, not a private account feature.
- Firebase config is public client configuration. Firestore security rules are the access control. Never place a service-account key in the website or repository.
- The Firebase Spark plan has no-cost quotas and no billing details are needed to get started. Firebase documents 50,000 Firestore reads and 20,000 writes per day for the example no-cost Spark usage; if a product's no-cost quota is exceeded, that product can be unavailable until its quota resets. Monitor the Firebase console if traffic grows.

## Files

- `firebase-config.js`: public Firebase web-app config placeholder.
- `attic_radar_shared_favorites.js`: anonymous auth, shared Firestore listener, and save/remove client.
- `firestore.rules`: narrow rules for the single shared list.
- `data/favorites.json`: one-time seed for a new shared list.
- `.github/workflows/collect.yml` and `.github/workflows/deploy-pages.yml`: include the config and client in all published Pages builds.

The old GitHub issue-based save flow is retired. A visitor's heart click no longer opens GitHub.
