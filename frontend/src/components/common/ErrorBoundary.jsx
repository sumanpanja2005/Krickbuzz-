import React from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Unexpected rendering error" };
  }

  componentDidCatch(error, info) {
    console.error("Krikbuzz ErrorBoundary caught:", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-navy-950 p-6">
          <div className="kb-card max-w-md p-8 text-center">
            <AlertTriangle className="mx-auto mb-4 h-12 w-12 text-rose-400" />
            <h1 className="font-display text-xl font-bold text-white">Something went wrong</h1>
            <p className="mt-2 text-sm text-slate-400">{this.state.message}</p>
            <button
              onClick={() => window.location.reload()}
              className="kb-btn-primary mt-6"
            >
              <RotateCcw className="h-4 w-4" />
              Reload Application
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
