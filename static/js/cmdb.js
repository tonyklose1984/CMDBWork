/* CMDBWork v2.0 Frontend Utilities & ECharts Helpers */

function getCsrfToken() {
    const cookieVal = document.cookie
        .split(";")
        .map((c) => c.trim())
        .find((c) => c.startsWith("csrftoken="));
    if (cookieVal) {
        return decodeURIComponent(cookieVal.split("=")[1]);
    }
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
}

function showToast(message, type = "info") {
    let container = document.getElementById("toast-container");
    if (!container) {
        container = document.createElement("div");
        container.id = "toast-container";
        container.className = "toast-container";
        document.body.appendChild(container);
    }
    const el = document.createElement("div");
    el.className = "toast";
    if (type === "error") {
        el.style.borderColor = "rgba(244, 63, 94, 0.55)";
        el.style.color = "#fda4af";
    } else if (type === "success") {
        el.style.borderColor = "rgba(16, 185, 129, 0.55)";
        el.style.color = "#6ee7b7";
    }
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
        el.style.opacity = "0";
        el.style.transition = "opacity 0.25s ease";
        setTimeout(() => el.remove(), 260);
    }, 3400);
}

function initModals() {
    document.querySelectorAll("[data-modal-open]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const target = document.getElementById(btn.getAttribute("data-modal-open"));
            if (target) target.classList.add("open");
        });
    });

    document.querySelectorAll("[data-modal-close]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const modal = btn.closest(".modal-backdrop");
            if (modal) modal.classList.remove("open");
        });
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
        backdrop.addEventListener("click", (e) => {
            if (e.target === backdrop) backdrop.classList.remove("open");
        });
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
        }
    });
}

function initCopyButtons() {
    document.querySelectorAll("[data-copy]").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const text = btn.getAttribute("data-copy") || "";
            try {
                await navigator.clipboard.writeText(text);
                showToast("已复制到剪贴板", "success");
            } catch {
                const ta = document.createElement("textarea");
                ta.value = text;
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                ta.remove();
                showToast("已复制到剪贴板", "success");
            }
        });
    });
}

function initLiveClock() {
    const el = document.getElementById("live-clock-text");
    if (!el) return;
    const render = () => {
        const now = new Date();
        const pad = (n) => String(n).padStart(2, "0");
        el.textContent = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    };
    render();
    setInterval(render, 1000);
}

const CMDBCharts = {
    instances: [],

    register(chart) {
        this.instances.push(chart);
        return chart;
    },

    renderLineMetrics(containerId, payload) {
        const el = document.getElementById(containerId);
        if (!el || typeof echarts === "undefined") return null;
        let chart = echarts.getInstanceByDom(el);
        if (!chart) {
            chart = this.register(echarts.init(el));
        }

        const option = {
            backgroundColor: "transparent",
            tooltip: {
                trigger: "axis",
                backgroundColor: "rgba(15, 23, 42, 0.94)",
                borderColor: "rgba(56, 189, 248, 0.35)",
                textStyle: { color: "#f8fafc", fontSize: 12 },
            },
            legend: {
                top: 2,
                right: 8,
                textStyle: { color: "#94a3b8", fontSize: 12 },
            },
            grid: { left: 42, right: 20, top: 38, bottom: 28 },
            xAxis: {
                type: "category",
                boundaryGap: false,
                data: payload.labels || [],
                axisLine: { lineStyle: { color: "rgba(148,163,184,0.22)" } },
                axisLabel: { color: "#64748b", fontSize: 11 },
            },
            yAxis: {
                type: "value",
                min: 0,
                max: 100,
                axisLabel: { color: "#64748b", fontSize: 11, formatter: "{value}%" },
                splitLine: { lineStyle: { color: "rgba(148,163,184,0.1)", type: "dashed" } },
            },
            series: [
                {
                    name: "CPU 使用率",
                    type: "line",
                    smooth: true,
                    symbol: "circle",
                    symbolSize: 5,
                    data: payload.cpu || [],
                    lineStyle: { width: 2.5, color: "#06b6d4" },
                    itemStyle: { color: "#06b6d4" },
                    areaStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: "rgba(6, 182, 212, 0.32)" },
                            { offset: 1, color: "rgba(6, 182, 212, 0.01)" },
                        ]),
                    },
                },
                {
                    name: "内存使用率",
                    type: "line",
                    smooth: true,
                    symbol: "circle",
                    symbolSize: 5,
                    data: payload.mem || [],
                    lineStyle: { width: 2.5, color: "#6366f1" },
                    itemStyle: { color: "#6366f1" },
                    areaStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: "rgba(99, 102, 241, 0.25)" },
                            { offset: 1, color: "rgba(99, 102, 241, 0.01)" },
                        ]),
                    },
                },
                {
                    name: "磁盘使用率",
                    type: "line",
                    smooth: true,
                    symbol: "none",
                    data: payload.disk || [],
                    lineStyle: { width: 2, type: "dashed", color: "#10b981" },
                    itemStyle: { color: "#10b981" },
                },
            ],
        };
        chart.setOption(option);
        return chart;
    },

    renderEnvDonut(containerId, data) {
        const el = document.getElementById(containerId);
        if (!el || typeof echarts === "undefined") return null;
        let chart = echarts.getInstanceByDom(el);
        if (!chart) {
            chart = this.register(echarts.init(el));
        }
        chart.setOption({
            backgroundColor: "transparent",
            tooltip: {
                trigger: "item",
                backgroundColor: "rgba(15, 23, 42, 0.94)",
                borderColor: "rgba(56, 189, 248, 0.35)",
                textStyle: { color: "#f8fafc", fontSize: 12 },
                formatter: "{b}: {c} 台 ({d}%)",
            },
            legend: {
                bottom: 0,
                textStyle: { color: "#94a3b8", fontSize: 12 },
            },
            color: ["#f43f5e", "#f59e0b", "#06b6d4", "#10b981", "#6366f1"],
            series: [
                {
                    name: "资产环境分布",
                    type: "pie",
                    radius: ["50%", "74%"],
                    center: ["50%", "44%"],
                    avoidLabelOverlap: true,
                    itemStyle: {
                        borderRadius: 6,
                        borderColor: "#0f172a",
                        borderWidth: 2,
                    },
                    label: { show: false },
                    emphasis: {
                        label: {
                            show: true,
                            fontSize: 13,
                            fontWeight: "bold",
                            color: "#f8fafc",
                        },
                    },
                    data: data && data.length ? data : [{ name: "暂无资产", value: 1 }],
                },
            ],
        });
        return chart;
    },
};

window.addEventListener("resize", () => {
    CMDBCharts.instances.forEach((c) => c && c.resize());
});

document.addEventListener("DOMContentLoaded", () => {
    initModals();
    initCopyButtons();
    initLiveClock();
});
