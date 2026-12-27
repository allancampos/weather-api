import type { RouteObject } from "react-router";

import { Layout } from "./components/layout/Layout";
import { MembersOnly } from "./components/layout/MembersOnly";
import { CrashPage } from "./pages/CrashPage";
import { LandingPage } from "./pages/LandingPage";
import { NotFoundPage } from "./pages/NotFoundPage";

/** `lazy` pages are separate files that the browser fetches when someone goes there. */
export const routes: RouteObject[] = [
  {
    Component: Layout,
    ErrorBoundary: CrashPage,
    HydrateFallback: () => null,
    children: [
      { path: "/", Component: LandingPage },
      {
        path: "/login",
        lazy: async () => ({ Component: (await import("./pages/LoginPage")).LoginPage }),
      },
      {
        path: "/register",
        lazy: async () => ({ Component: (await import("./pages/RegisterPage")).RegisterPage }),
      },
      {
        path: "/weather/:lat/:lon",
        lazy: async () => ({ Component: (await import("./pages/WeatherPage")).WeatherPage }),
      },
      {
        Component: MembersOnly,
        children: [
          {
            path: "/dashboard",
            lazy: async () => ({
              Component: (await import("./pages/DashboardPage")).DashboardPage,
            }),
          },
          {
            path: "/favourites",
            lazy: async () => ({
              Component: (await import("./pages/FavouritesPage")).FavouritesPage,
            }),
          },
          {
            path: "/history",
            lazy: async () => ({ Component: (await import("./pages/HistoryPage")).HistoryPage }),
          },
          {
            path: "/profile",
            lazy: async () => ({ Component: (await import("./pages/ProfilePage")).ProfilePage }),
          },
        ],
      },
      { path: "*", Component: NotFoundPage },
    ],
  },
];
