import itertools
from collections import Counter
from random import randint

class DiceGameMDP:
    def __init__(self, n=6, c_max=10000, score_tab={(1,):100, (5,):50}):
        """
        初始化 MDP 模型
        :param n: 初始骰子数和重置骰子数
        :param c_max: 截断分数（当累计分数达到此值时，默认风险过高，强制选择 stop，防止无限递归）
        """
        self.n = n
        self._c_max = c_max
        self.score_tab = score_tab # 骰子点数组合与分数的对应关系 omega -> score
        self.memo = {} # 缓存 (c, k) -> (V, action)

    # ================= 动态缓存管理机制 =================
    @property
    def c_max(self):
        return self._c_max

    @c_max.setter
    def c_max(self, new_c_max):
        """
        拦截对 c_max 的修改。
        如果截断阈值发生了变化，则说明之前计算的所有 V(c,k) 期望值全部失效，必须清空缓存。
        """
        if new_c_max != self._c_max:
            self._c_max = new_c_max
            self.memo.clear()  # 核心修复点：清空旧缓存，释放内存并防止错误命中
    
    # ================= 规则参数区 (可自由替换) =================
    
    def get_score(self, omega):
        """定义 s(omega) 计分规则"""
        omega = tuple(sorted(omega)) # 排序以保证顺序无关性
        if omega in self.score_tab:
            return self.score_tab[omega]
        else:
            return 0

    def get_valid_subsets(self, roll_result):
        """
        获取当前投掷结果中，所有合法的有效计分组合 Omega(X)。
        roll_result: tuple, 例如 (1, 2, 5)
        返回: list of tuples, 例如 [(1,), (5,), (1, 5)]
        """
        valid_subsets = set()
        # 遍历所有可能的子集
        for i in range(1, len(roll_result) + 1):
            for subset in itertools.combinations(roll_result, i):
                # 只有当该子集能产生分数时，才视为有效组合
                if self.get_score(subset) > 0:
                    # 排序以去重
                    valid_subsets.add(tuple(sorted(subset)))
        return list(valid_subsets)

    def get_all_rolls_with_prob(self, k):
        """生成 k 个骰子所有可能的结果及其概率（为了简化计算，返回频数/总数）"""
        # 标准6面骰
        outcomes = itertools.product(range(1, 7), repeat=k)
        total_events = 6 ** k
        
        # 统计每种无序结果的出现次数，以优化后续遍历速度
        # 例如 (1, 2) 和 (2, 1) 在规则结算上是一样的
        counts = Counter(tuple(sorted(res)) for res in outcomes)
        return [(roll, count / total_events) for roll, count in counts.items()]

    # ================= 核心求解区 =================

    def get_state_value(self, c, k):
        """
        核心值迭代计算接口
        :param c: 当前累计分数
        :param k: 当前手头骰子数
        :return: (最优期望得分V, 最优动作'stop'/'roll')
        """
        # 1. 递归终止条件
        if c >= self.c_max:
            return float(c), 'stop'
        
        # 2. 缓存命中判断
        if (c, k) in self.memo:
            return self.memo[(c, k)]
        
        # 3. 计算 Stop 动作的价值
        v_stop = float(c)
        
        # 4. 计算 Roll 动作的期望价值
        v_roll = 0.0
        rolls_with_prob = self.get_all_rolls_with_prob(k)
        
        for roll, prob in rolls_with_prob:
            valid_omegas = self.get_valid_subsets(roll)
            
            if not valid_omegas:
                # 爆仓：0分，不再累加
                u_x = 0.0 
            else:
                # 寻找能带来最大后续期望价值的最优 omega
                max_u = 0.0
                for omega in valid_omegas:
                    omega_score = self.get_score(omega)
                    c_next = c + omega_score
                    k_next = k - len(omega)
                    
                    # 核心机制：骰子用完，重新获得 n 个
                    if k_next == 0:
                        k_next = self.n
                        
                    # 递归计算后续价值（只取V值，不需要action）
                    future_v, _ = self.get_state_value(c_next, k_next)
                    if future_v > max_u:
                        max_u = future_v
                u_x = max_u
                
            v_roll += prob * u_x
            
        # 5. 比较并记录最优解
        if v_stop >= v_roll:
            best_action = 'stop'
            best_v = v_stop
        else:
            best_action = 'roll'
            best_v = v_roll
            
        self.memo[(c, k)] = (best_v, best_action)
        return best_v, best_action

    def get_optimal_omega(self, c, k, roll_result):
        """
        当玩家选择 Roll 并掷出具体结果后，调用此函数获取最优选牌策略
        :param c: 掷骰子前的累计分数
        :param k: 掷出这些骰子时的数量 (即 len(roll_result))
        :param roll_result: 实际掷骰结果 tuple
        :return: 最优的骰子组合 omega_optimal (tuple)
        """
        valid_omegas = self.get_valid_subsets(roll_result)
        if not valid_omegas:
            return () # 爆仓，无牌可留
        
        best_omega = None
        max_expected_v = -1
        
        for omega in valid_omegas:
            c_next = c + self.get_score(omega)
            k_next = k - len(omega)
            if k_next == 0:
                k_next = self.n
                
            future_v, _ = self.get_state_value(c_next, k_next)
            if future_v > max_expected_v:
                max_expected_v = future_v
                best_omega = omega
                
        return best_omega

# ================= 测试调用 =================
if __name__ == "__main__":
    game = DiceGameMDP(n=6, c_max=3000) # 考虑到运算时间，测试时 C_MAX 设为 3000
    
    current_c = 400
    current_k = 3
    
    # 1. 询问在当前状态应该怎么办
    v, action = game.get_state_value(current_c, current_k)
    print(f"状态 c={current_c}, k={current_k}:")
    print(f"期望总得分为: {v:.2f}, 建议动作: {action}")
    
    # 2. 假设建议是 Roll，我们“掷出”了 (1, 2, 5)
    roll = tuple(randint(1, 6) for _ in range(current_k))
    best_omega = game.get_optimal_omega(current_c, current_k, roll)
    print(f"\n假设您掷出了 {roll}，为了最大化期望：")
    print(f"最优的提取组合 omega_optimal 为: {best_omega} (得分: {game.get_score(best_omega)})")