import tkinter as tk
from tkinter import messagebox
import itertools
from collections import Counter
import mdp  # 导入你刚刚写好的 mdp.py

def generate_kcd_score_tab():
    """
    根据《天国：拯救》规则，穷举所有合法的有效计分组合。
    合法组合不能包含“废牌”（例如单独的2、3、4、6），每个骰子都必须能贡献分数。
    """
    score_tab = {}
    # 穷举 1 到 6 个骰子的所有组合
    for i in range(1, 7):
        for combo in itertools.combinations_with_replacement(range(1, 7), i):
            counts = Counter(combo)
            score = 0
            is_valid = True
            
            for num, count in counts.items():
                if count >= 3:
                    # 三个及以上的同点数
                    base_score = 1000 if num == 1 else num * 100
                    # 4个是3个的两倍，5个是4个的两倍...即每次翻倍
                    multiplier = 2 ** (count - 3) 
                    score += base_score * multiplier
                elif num == 1:
                    score += count * 100
                elif num == 5:
                    score += count * 50
                else:
                    # 如果包含不到3个的2,3,4,6，说明有无法计分的废牌，该组合不成立
                    is_valid = False
                    break
                    
            if is_valid and score > 0:
                score_tab[tuple(sorted(combo))] = score
                
    return score_tab


class DiceAssistantApp:
    def __init__(self, root):
        self.root = root
        self.root.title("天国拯救：骰子大师辅助器")
        self.root.geometry("450x450")
        self.root.configure(padx=20, pady=20)

        # 初始化游戏核心逻辑
        self.score_tab = generate_kcd_score_tab()
        self.mdp_model = mdp.DiceGameMDP(n=6, c_max=5000, score_tab=self.score_tab)

        # UI 构建
        self.create_widgets()

    def create_widgets(self):
        # 1. 目标分数
        tk.Label(self.root, text="游戏目标总分 (默认5000):").grid(row=0, column=0, sticky="w", pady=5)
        self.entry_goal = tk.Entry(self.root, width=15)
        self.entry_goal.insert(0, "5000")
        self.entry_goal.grid(row=0, column=1, pady=5)

        # 2. 已安全入账的分数
        tk.Label(self.root, text="你已安全累计的分数 (对应左侧):").grid(row=1, column=0, sticky="w", pady=5)
        self.entry_banked = tk.Entry(self.root, width=15)
        self.entry_banked.insert(0, "0")
        self.entry_banked.grid(row=1, column=1, pady=5)

        # 3. 本轮回合已得
        tk.Label(self.root, text="本回合已拿到的分数 (c):").grid(row=2, column=0, sticky="w", pady=5)
        self.entry_turn_score = tk.Entry(self.root, width=15)
        self.entry_turn_score.insert(0, "0")
        self.entry_turn_score.grid(row=2, column=1, pady=5)

        # 4. 当前投掷结果
        tk.Label(self.root, text="当前投掷出的点数 (用空格隔开):").grid(row=3, column=0, sticky="w", pady=5)
        self.entry_roll = tk.Entry(self.root, width=15)
        self.entry_roll.insert(0, "1 5 2 2 3")
        self.entry_roll.grid(row=3, column=1, pady=5)
        
        tk.Label(self.root, text="例如: 1 5 2 2 3", fg="gray", font=("", 8)).grid(row=4, column=1, sticky="w")

        # 5. 计算按钮
        self.btn_calc = tk.Button(self.root, text="💡 计算最优策略", command=self.calculate, bg="#4CAF50", fg="white", font=("", 12, "bold"))
        self.btn_calc.grid(row=5, column=0, columnspan=2, pady=20, ipadx=20)

        # 6. 结果显示区
        self.lbl_result = tk.Label(self.root, text="等待输入...", justify="left", font=("", 11), fg="#333333", bg="#e0e0e0", relief="sunken", padx=10, pady=10)
        self.lbl_result.grid(row=6, column=0, columnspan=2, sticky="we")

    def calculate(self):
        try:
            # 读取输入
            goal = int(self.entry_goal.get())
            banked = int(self.entry_banked.get())
            c = int(self.entry_turn_score.get())
            roll_str = self.entry_roll.get().strip()

            if not roll_str:
                messagebox.showerror("错误", "请输入投掷结果！")
                return

            roll = tuple(sorted(int(x) for x in roll_str.split()))
            k = len(roll)

            if k < 1 or k > 6:
                messagebox.showerror("错误", "骰子数量必须在 1 到 6 之间！")
                return
            if any(d < 1 or d > 6 for d in roll):
                messagebox.showerror("错误", "骰子点数必须是 1 到 6！")
                return

            # 动态调整 MDP 的截断阈值
            # 实际上，只要 本回合得分 >= 目标分 - 安全累计分，我们就可以稳赢，强制 Stop
            self.mdp_model.c_max = max(1, goal - banked)

            if c >= self.mdp_model.c_max:
                self.lbl_result.config(text="🎉 提示：你现有的分数已经足够赢得比赛！\n建议：立刻终止回合，结算胜利！")
                return

            self.lbl_result.config(text="正在推演后续概率，请稍候...")
            self.root.update()

            # --- 核心计算 ---
            # 1. 计算应该拿走哪些骰子
            best_omega = self.mdp_model.get_optimal_omega(c, k, roll)

            if not best_omega:
                res_text = "💥 爆仓 (Bust)！\n无有效得分组合，本回合强制结束。\n分数为0。"
            else:
                # 2. 计算拿走这些骰子后的下一个状态
                omega_score = self.mdp_model.get_score(best_omega)
                c_next = c + omega_score
                k_next = k - len(best_omega)
                
                if k_next == 0:
                    k_next = self.mdp_model.n  # 重新获得全部骰子

                # 3. 询问在下一个状态，是见好就收，还是继续投掷剩余骰子
                v_next, next_action = self.mdp_model.get_state_value(c_next, k_next)
                
                action_cn = "🎲 继续投掷 (Roll)" if next_action == 'roll' else "🛑 终止回合，拿走分数 (Stop)"

                res_text = (
                    f"【1】 最优选牌组合: {best_omega} (获得 {omega_score} 分)\n\n"
                    f"【2】 结算后本轮累计: {c_next} 分\n"
                    f"      剩余骰子数量: {k_next} 个\n\n"
                    f"【3】 下一步建议: {action_cn}\n"
                    f"      (采取此策略的期望最终得分为: {v_next:.0f}分)"
                )

            self.lbl_result.config(text=res_text)

        except ValueError:
            messagebox.showerror("错误", "输入格式有误，请确保输入的是数字，并且点数之间用空格隔开。")


if __name__ == "__main__":
    root = tk.Tk()
    app = DiceAssistantApp(root)
    root.mainloop()