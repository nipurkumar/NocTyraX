import type { ReactNode } from "react";
import { DemoShell } from "./workspace";
import "./workspace.css";
import "./modules.css";
import "./studio.css";

export default function Layout({children}:{children:ReactNode}) { return <DemoShell>{children}</DemoShell>; }
