/*
 * Attic Radar one-click shared Saved Finds.
 *
 * Uses Firebase Anonymous Auth + Cloud Firestore. Visitors are silently signed
 * in with temporary anonymous identities; there is no sign-in screen and no
 * GitHub issue flow. Firestore onSnapshot keeps all visitors' lists in sync.
 */
(function (root) {
  "use strict";

  const SDK_VERSION = "13.5.1";
  const SDK_BASE = "https://www.gstatic.com/firebasejs/" + SDK_VERSION;
  const APP_NAME = "attic-radar-shared-favorites";
  const DOCUMENT_PATH = ["publicData", "sharedFavorites"];
  const MAX_IDS = 1000;
  const MAX_ID_LENGTH = 1024;

  function normalizeIds(values) {
    if (!Array.isArray(values)) return [];
    const ids = [];
    const seen = new Set();
    for (const value of values) {
      if (typeof value !== "string") continue;
      const id = value.trim();
      if (!id || id.length > MAX_ID_LENGTH || /[\u0000-\u001f\u007f]/.test(id)) continue;
      if (seen.has(id)) continue;
      seen.add(id);
      ids.push(id);
      if (ids.length >= MAX_IDS) break;
    }
    return ids;
  }

  function hasFirebaseConfig(config) {
    return Boolean(
      config &&
      typeof config === "object" &&
      typeof config.apiKey === "string" && config.apiKey.trim() &&
      typeof config.authDomain === "string" && config.authDomain.trim() &&
      typeof config.projectId === "string" && config.projectId.trim() &&
      typeof config.appId === "string" && config.appId.trim()
    );
  }

  async function loadSdk() {
    const [appSdk, authSdk, firestoreSdk] = await Promise.all([
      import(SDK_BASE + "/firebase-app.js"),
      import(SDK_BASE + "/firebase-auth.js"),
      import(SDK_BASE + "/firebase-firestore.js")
    ]);
    return { appSdk, authSdk, firestoreSdk };
  }

  async function connect(options) {
    const settings = options && typeof options === "object" ? options : {};
    const config = settings.config || root.ATTIC_RADAR_FIREBASE_CONFIG;
    if (!hasFirebaseConfig(config)) {
      throw new Error("The shared-save service needs its one-time Firebase project setup.");
    }

    const sdk = settings.sdk || await loadSdk();
    const { appSdk, authSdk, firestoreSdk } = sdk;
    let app;
    try {
      app = appSdk.getApp(APP_NAME);
    } catch (_) {
      app = appSdk.initializeApp(config, APP_NAME);
    }

    const auth = authSdk.getAuth(app);
    if (!auth.currentUser) {
      await authSdk.signInAnonymously(auth);
    }

    const db = firestoreSdk.getFirestore(app);
    const sharedRef = firestoreSdk.doc(db, DOCUMENT_PATH[0], DOCUMENT_PATH[1]);
    const seedIds = normalizeIds(settings.seedIds || []);

    // The seed is imported only when the shared Firestore document is first
    // created. Existing shared saves and removals are never overwritten by
    // a stale copy of data/favorites.json on a later page load.
    await firestoreSdk.runTransaction(db, async (transaction) => {
      const snapshot = await transaction.get(sharedRef);
      if (!snapshot.exists()) {
        transaction.set(sharedRef, {
          ids: seedIds,
          updatedAt: firestoreSdk.serverTimestamp()
        });
      }
    });

    let currentIds = [];
    let hasSnapshot = false;
    const subscribers = new Set();

    const unsubscribeSnapshot = firestoreSdk.onSnapshot(
      sharedRef,
      (snapshot) => {
        if (!snapshot.exists()) {
          currentIds = [];
        } else {
          currentIds = normalizeIds(snapshot.data()?.ids);
        }
        hasSnapshot = true;
        for (const listener of subscribers) {
          try {
            listener(currentIds.slice());
          } catch (error) {
            console.error("Attic Radar favorites listener failed:", error);
          }
        }
      },
      (error) => {
        for (const listener of subscribers) {
          try {
            listener(null, error);
          } catch (_) {
            // A failed UI subscriber must not interrupt the other listeners.
          }
        }
      }
    );

    return {
      subscribe(onChange) {
        if (typeof onChange !== "function") {
          throw new TypeError("A favorites change listener is required.");
        }
        subscribers.add(onChange);
        if (hasSnapshot) onChange(currentIds.slice());
        return () => subscribers.delete(onChange);
      },

      async setSaved(rawId, shouldSave) {
        const id = String(rawId || "").trim();
        if (!id || id.length > MAX_ID_LENGTH || /[\u0000-\u001f\u007f]/.test(id)) {
          throw new Error("That saved-find ID is invalid.");
        }
        if (typeof shouldSave !== "boolean") {
          throw new TypeError("The saved state must be true or false.");
        }

        // A transaction makes rapid clicks from different visitors safe.
        // It avoids writes when another visitor has already made the same change.
        return firestoreSdk.runTransaction(db, async (transaction) => {
          const snapshot = await transaction.get(sharedRef);
          if (!snapshot.exists()) {
            throw new Error("The shared saved-finds document is missing.");
          }
          const ids = normalizeIds(snapshot.data()?.ids);
          const alreadySaved = ids.includes(id);
          if (alreadySaved === shouldSave) return false;
          if (shouldSave && ids.length >= MAX_IDS) {
            throw new Error("The shared saved-finds list has reached its limit.");
          }
          transaction.update(sharedRef, {
            ids: shouldSave
              ? firestoreSdk.arrayUnion(id)
              : firestoreSdk.arrayRemove(id),
            updatedAt: firestoreSdk.serverTimestamp()
          });
          return true;
        });
      },

      getIds() {
        return currentIds.slice();
      },

      disconnect() {
        subscribers.clear();
        unsubscribeSnapshot();
      }
    };
  }

  root.AtticRadarSharedFavorites = Object.freeze({
    connect,
    normalizeIds,
    sdkVersion: SDK_VERSION
  });
})(typeof window !== "undefined" ? window : globalThis);
