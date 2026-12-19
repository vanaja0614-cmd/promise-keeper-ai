import { AuthProvider } from "./context/AuthContext";
import { PromiseKeeperProvider } from "./context/PromiseKeeperContext";
import { AppRoutes } from "./routes/AppRoutes";

export default function App() {
  return (
    <AuthProvider>
      <PromiseKeeperProvider>
        <AppRoutes />
      </PromiseKeeperProvider>
    </AuthProvider>
  );
}
