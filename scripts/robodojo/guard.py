"""独立宿主的单次执行守卫。仅在正式评测进程内导入。"""
import os,runpy,json
from pathlib import Path
from env.seed_manager.seed_manager import SeedManager
original=SeedManager.get_seeds
def once(self,max_count=None):
    if self.idx or self.eval_seed!=0 or self.num_envs!=1 or max_count!=1:
        raise RuntimeError("拒绝额外场景、替补或非零种子")
    seeds=original(self,max_count)
    if seeds!=[0] or Path(self.seed_info[0]['scene_layout']).name!=self.task_name+'_0.json':
        raise RuntimeError("场景序号不符")
    with (Path(os.environ['ROZ_DOJO_EPISODE_DIR'])/'layout.json').open('x') as f:
        json.dump(dict(seed=self.eval_seed,layout=seeds,task=self.task_name),f)
    return seeds
if __name__=='__main__':
    SeedManager.get_seeds=once
    runpy.run_path('src/eval_client/main.py',run_name='__main__')
