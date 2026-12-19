# Signal & Credit Lab

两个可直接动手的数值实验。一个观察无线接收机在噪声下的表现，另一个检验信贷策略换到后续月份是否仍然有效。每个实验都提供交互图表、CSV 导出、Python 实现和可复现测试。

**[打开通信算法实验](https://shangdangejuyuan.github.io/signal-credit-lab/#radio)**　　**[打开银行风控实验](https://shangdangejuyuan.github.io/signal-credit-lab/#credit)**　　[下载离线版](https://raw.githubusercontent.com/shangdangejuyuan/signal-credit-lab/main/docs/index.html)

下载离线版时请把文件保存为 `index.html`，用浏览器打开。页面内置 Python 生成的实验数据，切换参数时读取对应结果，无需服务端、账号或 API 密钥。

## 通信算法实验

[![ZF 与 MMSE 误码率曲线和 QPSK 星座图](previews/radio.png)](https://shangdangejuyuan.github.io/signal-credit-lab/#radio)

**发射信道越来越相似时，接收端如何分开两路信号？**

将每流 Eᵦ/N₀ 保持在 10 dB，把发射相关系数从 0 调到 0.90。ZF 的实测误码率从 2.2890% 上升到 9.5595%，MMSE 从 1.5528% 上升到 5.3190%。在后一种条件下，两种检测器处理同一批 400,000 个比特，MMSE 少判错 16,962 个比特。

- **可操作项**　4 档发射相关性、11 档信噪比、两个检测器的第一路星座图。
- **校验方式**　用单天线 AWGN 理论值和独立瑞利信道下的 ZF 理论值分别检查归一化。
- **模型边界**　未编码 Gray QPSK，2×2 平坦衰落，接收端准确知道信道和噪声功率。

[仿真代码](radio/simulate.py)　[公式和假设](radio/README.md)　[数值测试](radio/test_simulate.py)

## 银行金融科技实验

[![信贷阈值扫描与分组校准](previews/credit.png)](https://shangdangejuyuan.github.io/signal-credit-lab/#credit)

**同一个审批阈值，在后续月份还能保持相同的结果吗？**

20,000 条合成申请按时间分成训练、验证和测试三段。SQLite 对每笔申请只使用此前已经可见的流水，NumPy 拟合带正则化的逻辑回归。假设每笔正常履约贡献 100 元，违约损失 900 元，拒绝不计损益。验证期选出的阈值为 9%。

| 固定阈值 9% | 验证期 | 测试期 |
| --- | ---: | ---: |
| 申请笔数 | 4,000 | 4,000 |
| 通过笔数 | 2,520 | 2,405 |
| 通过样本中违约笔数 | 101 | 139 |
| 通过样本坏账率 | 4.01% | 5.78% |
| 模拟净收益 | 151,000 元 | 101,500 元 |
| ROC AUC | 0.7933 | 0.7712 |

切换验证期和测试期，观察最高风险组的实际违约率和预测概率。手动拖动阈值只用于敏感性分析。若依照测试期表现重新选择策略，需要另外留出数据做检验。

**本实验只使用虚构数据，所有收益均为假设下的模拟值，仅供教学，不用于真实信贷审批。**

[时点特征 SQL](credit/features.sql)　[回测代码](credit/backtest.py)　[模型和时间切分](credit/README.md)　[单元测试](credit/test_backtest.py)

## 本地复现

使用 Python 3.10 或更新版本，唯一的第三方 Python 依赖为 NumPy。示例结果使用 NumPy 2.3.5。先在仓库根目录执行以下命令。

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s radio -v
python -m unittest discover -s credit -v
python build.py
python -m unittest test_page -v
```

`build.py` 重新运行两组实验，将汇总结果、模板、样式和原生 JavaScript 写入 [docs/index.html](docs/index.html)。打开该文件即可离线演示。用固定种子单独生成数据时执行以下命令。

```bash
python radio/simulate.py --symbols 100000 --seed 2028 --output radio.json
python credit/backtest.py --seed 42 --output credit.json
```

前端源文件位于 [web](web/)。改动模型、模板、样式或交互逻辑后，请重新运行构建与测试。提交中的预览图展示默认参数。
