"""按实例交替执行两个抓取子任务。自检实例不计分。"""

COUNT = 50


def cases(tasks, run, read):
    return [(task, seed) for seed in run["seeds"] for task in tasks]
