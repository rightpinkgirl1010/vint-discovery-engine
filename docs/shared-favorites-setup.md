# One-click shared Saved Finds

## Visitor experience

A visitor clicks a heart once. Attic Radar silently creates a Firebase anonymous session for that browser, writes the change to one shared Firestore document, and updates the Saved Finds view for everyone through a real-time listener. These real-time updates reach every visitor. Visitors do **not** need a GitHub account, Google sign-in, email, password, or visible account flow.

## One-time Firebase setup

The site uses the existing Firebase Spark project `a1233333` and its public web-app configuration in `firebase-config.js`. These browser configuration values identify the project; they are not admin credentials. Never publish a service-account key.

1. In Firebase Console, open Authentication → Sign-in method and enable **Anonymous**.
2. In Authentication → Settings → Authorized domains, add `rightpinkgirl1010.github.io` if it is not already listed.
3. Create a Cloud Firestore database in **Native mode**.
4. Open Firestore Rules and publish the repository's `firestore.rules` exactly as written.
5. Confirm the public web app's API key, project ID, auth domain and app ID match `firebase-config.js`.

The first visitor initializes the shared document from `data/favorites.json`. Later page loads never overwrite it with the seed. Saves and removals use Firestore transactions and live listeners, so two visitors' changes are synchronized without taking anyone to GitHub.

## Privacy and limits

Visitors are authenticated anonymously. The feature does not ask for names, emails, passwords or GitHub accounts. The shared list is public to visitors who use the app. Only public listing IDs are stored. Manual browser-only entries cannot be shared because they are not part of the public inventory. Firestore security rules restrict each write to adding or removing one listing ID.
