import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";

import { createQueryClient } from "./api/queryClient";
import "./index.css";
import { Providers } from "./Providers";
import { routes } from "./routes";

const root = document.getElementById("root");
if (root === null) throw new Error("index.html has no element with the ID root");

const router = createBrowserRouter(routes);

createRoot(root).render(
  <StrictMode>
    <Providers client={createQueryClient()}>
      <RouterProvider router={router} />
    </Providers>
  </StrictMode>,
);
