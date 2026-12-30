import { fireEvent, render, screen, act, cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PlaceSearch } from "./PlaceSearch";

vi.mock("../lib/placeSearch", () => ({
  searchPlaces: vi.fn(),
  getPlaceLocation: vi.fn(async () => [-121.71, 45.33]),
  isPlaceSearchConfigurationError: (error: unknown) => Boolean(error && typeof error === "object" && "status" in error && error.status === 403),
  isPlaceSearchLimit: (error: unknown) => Boolean(error && typeof error === "object" && "status" in error && error.status === 429)
}));
import { getPlaceLocation, searchPlaces } from "../lib/placeSearch";
const search = vi.mocked(searchPlaces);
const places = [{ id: "timberline", gid: "timberline", name: "Timberline Lodge", context: "Mount Hood, Oregon" }];

describe("PlaceSearch", () => {
  afterEach(() => { cleanup(); vi.useRealTimers(); vi.clearAllMocks(); });
  it("debounces superseded input and supports keyboard selection", async () => {
    vi.useFakeTimers(); search.mockResolvedValue(places);
    const onSelect = vi.fn();
    render(<PlaceSearch focus={() => [-121.7, 45.3]} onSelect={onSelect} />);
    const input = screen.getByRole("combobox");
    const wrapper = input.parentElement!;
    const toggle = screen.getByRole("button", { name: "Open place search" });
    fireEvent.click(toggle);
    expect(wrapper).toHaveClass("is-mobile-expanded");
    const close = screen.getByRole("button", { name: "Close place search" });
    fireEvent.click(close);
    expect(wrapper).not.toHaveClass("is-mobile-expanded");
    fireEvent.click(screen.getByRole("button", { name: "Open place search" }));
    expect(wrapper).toHaveClass("is-mobile-expanded");
    fireEvent.change(input, { target: { value: "Tim" } });
    await act(async () => { vi.advanceTimersByTime(200); });
    fireEvent.change(input, { target: { value: "Timberline" } });
    await act(async () => { vi.advanceTimersByTime(299); await Promise.resolve(); await Promise.resolve(); });
    expect(search).not.toHaveBeenCalled();
    await act(async () => { vi.advanceTimersByTime(1); await Promise.resolve(); await Promise.resolve(); });
    expect(search).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("option", { name: /Timberline Lodge/ })).toBeInTheDocument();
    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Enter" });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(getPlaceLocation).toHaveBeenCalledWith("timberline", expect.any(AbortSignal));
    expect(onSelect).toHaveBeenCalledWith({ ...places[0], center: [-121.71, 45.33] });
    expect(wrapper).not.toHaveClass("is-mobile-expanded");
    expect(document.activeElement).not.toBe(input);
  });
  it("aborts an in-flight request when the query changes", async () => {
    vi.useFakeTimers();
    let requestSignal: AbortSignal | undefined;
    search.mockImplementation((_query, _focus, signal) => {
      requestSignal = signal;
      return new Promise(() => {});
    });
    render(<PlaceSearch focus={() => [-121.7, 45.3]} onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "Timberline" } });
    await act(async () => { vi.advanceTimersByTime(300); });
    expect(requestSignal?.aborted).toBe(false);
    fireEvent.change(input, { target: { value: "Government Camp" } });
    expect(requestSignal?.aborted).toBe(true);
  });
  it("shows empty, provider limit, and network errors accessibly", async () => {
    vi.useFakeTimers();
    render(<PlaceSearch focus={() => [-121.7, 45.3]} onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox");
    search.mockResolvedValueOnce([]);
    fireEvent.change(input, { target: { value: "empty" } });
    await act(async () => { vi.advanceTimersByTime(300); await Promise.resolve(); await Promise.resolve(); });
    expect(screen.getByRole("status")).toHaveTextContent("No places found");
    search.mockRejectedValueOnce(Object.assign(new Error("limit"), { status: 429 }));
    fireEvent.change(input, { target: { value: "limited" } });
    await act(async () => { vi.advanceTimersByTime(300); await Promise.resolve(); await Promise.resolve(); });
    expect(screen.getByRole("status")).toHaveTextContent("temporarily limited");
    search.mockRejectedValueOnce(Object.assign(new Error("forbidden"), { status: 403 }));
    fireEvent.change(input, { target: { value: "blocked" } });
    await act(async () => { vi.advanceTimersByTime(300); await Promise.resolve(); await Promise.resolve(); });
    expect(screen.getByRole("status")).toHaveTextContent("not enabled for this provider account or domain");
    search.mockRejectedValueOnce(new Error("network"));
    fireEvent.change(input, { target: { value: "offline" } });
    await act(async () => { vi.advanceTimersByTime(300); await Promise.resolve(); await Promise.resolve(); });
    expect(screen.getByRole("status")).toHaveTextContent("unavailable");
  });
});
