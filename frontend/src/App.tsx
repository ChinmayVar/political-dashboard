import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { About } from "./pages/About";
import { MapView } from "./pages/MapView";
import { MemberProfile } from "./pages/MemberProfile";
import { Rankings } from "./pages/Rankings";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<MapView />} />
          <Route path="/rankings" element={<Rankings />} />
          <Route path="/member/:id" element={<MemberProfile />} />
          <Route path="/about" element={<About />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
