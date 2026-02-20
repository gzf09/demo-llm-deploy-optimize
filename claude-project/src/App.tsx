import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AppProvider } from "@/contexts/AppContext";
import AppLayout from "@/components/AppLayout";
import ServiceConfig from "@/pages/ServiceConfig";
import PerformanceAnalysis from "@/pages/PerformanceAnalysis";
import Benchmark from "@/pages/Benchmark";
import Comparison from "@/pages/Comparison";
import Records from "@/pages/Records";
import Deploy from "@/pages/Deploy";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <AppProvider>
        <Toaster />
        <Sonner />
        <BrowserRouter>
          <AppLayout>
            <Routes>
              <Route path="/" element={<Navigate to="/service-config" replace />} />
              <Route path="/service-config" element={<ServiceConfig />} />
              <Route path="/performance-analysis" element={<PerformanceAnalysis />} />
              <Route path="/benchmark" element={<Benchmark />} />
              <Route path="/comparison" element={<Comparison />} />
              <Route path="/records" element={<Records />} />
              <Route path="/deploy" element={<Deploy />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </AppLayout>
        </BrowserRouter>
      </AppProvider>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
