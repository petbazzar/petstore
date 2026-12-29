import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.uyimo.app",
  appName: "Uyimo",
  webDir: "out",
  android: {
    // Lets the WebView call http:// backends (LAN dev API) alongside https assets.
    allowMixedContent: true,
  },
  plugins: {
    Keyboard: {
      // Edge-to-edge Android: shrink the WebView so inputs stay above the keyboard.
      resizeOnFullScreen: true,
    },
  },
};

export default config;
