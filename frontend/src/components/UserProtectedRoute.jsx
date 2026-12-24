import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function UserProtectedRoute({ children }) {
  const { isUserAuthenticated } = useAuth();
  const location = useLocation();
  if (!isUserAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    );
  }
  return children;
}
