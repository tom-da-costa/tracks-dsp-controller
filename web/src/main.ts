import "./app.css";
import { mount } from "svelte";
import App from "./App.svelte";
import { enableZoom } from "./lib/zoom";

const target = document.getElementById("app");
if (!target) throw new Error("missing #app");

enableZoom(document.documentElement);

export default mount(App, { target });
