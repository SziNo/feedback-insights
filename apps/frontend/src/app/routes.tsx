import { Navigate, type RouteObject } from "react-router";
import { LoginPage } from "../auth/LoginPage";
import { PasswordPage } from "../auth/PasswordPage";
import { PASSWORD_PATH, RequireAuth } from "../auth/RequireAuth";
import { FeedbackDetailPage } from "../feedback/FeedbackDetailPage";
import { FeedbackListPage } from "../feedback/FeedbackListPage";
import { AppLayout } from "../layout/AppLayout";
import { NotFound } from "../layout/NotFound";

/** The routes, shared by the browser router and the tests' memory router. */
export const routes: RouteObject[] = [
  { path: "/login", element: <LoginPage /> },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          // The dashboard takes the start page in A8b.
          { index: true, element: <Navigate to="/feedback" replace /> },
          { path: PASSWORD_PATH, element: <PasswordPage /> },
          { path: "/feedback", element: <FeedbackListPage /> },
          { path: "/feedback/:id", element: <FeedbackDetailPage /> },
          { path: "*", element: <NotFound /> },
        ],
      },
    ],
  },
];
