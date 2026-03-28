import os
import re
import csv
import sys

# --- 配置参数 ---
TARGET_GROUP = 'ALL'  # 目标Group， 'ALL' 检索所有
DATA_DIR = r'E:\0.Information\4.Temp\StructLab\岩石力学部分\N1j双轴压缩\5.60MPa\data'
OUTPUT_FILE = 'damage_evolution.csv'

def main():
    
    target_group = 'ALL' if not TARGET_GROUP else str(TARGET_GROUP).strip()
    print(f"当前分析组别: {target_group}")

    if not os.path.exists(DATA_DIR):
        print(f"错误: 找不到目录 {DATA_DIR}")
        sys.exit(1)

    # 1. 文件扫描与分类
    base_filename = ""
    file_list = []
    
    re_ini = re.compile(r'^all_.*?(\d+)_ini\.dat$')
    re_data = re.compile(r'^all_.*?(\d+)\.dat$')
    
    for filename in os.listdir(DATA_DIR):
        if re_ini.match(filename):
            base_filename = filename
            continue
            
        match_data = re_data.match(filename)
        if match_data:
            timestep = int(match_data.group(1))
            file_list.append((timestep, filename))
            
    if not base_filename:
         print("错误: 未找到初始基准文件 (all_*_ini.dat)")
         sys.exit(1)
    if not file_list:
        print("错误: 未找到演化数据文件 (all_*.dat)")
        sys.exit(1)

    # 按 timestep 升序排序
    file_list.sort(key=lambda x: x[0])
    print(f"找到基准文件: {base_filename}")
    print(f"找到演化文件: {len(file_list)} 个")

    target_ids = set()
    initial_bonds = 0
    results = [] 

    # 2. 解析基准文件提取初始数据
    base_filepath = os.path.join(DATA_DIR, base_filename)
    match_base = re.search(r'_(\d+)_ini', base_filename)
    base_timestep = int(match_base.group(1)) if match_base else 0
            
    in_particle_data = False
    in_bond_data = False
    
    try:
        with open(base_filepath, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line_strip = line.strip()
                
                # 数据块由空行分隔
                if not line_strip:
                    in_particle_data = False
                    in_bond_data = False
                    continue
                
                if line_strip.startswith('index'):
                    in_particle_data = True
                    in_bond_data = False
                    continue
                elif line_strip.startswith('bond data'):
                    in_particle_data = False
                    in_bond_data = True
                    continue
                elif line_strip.startswith('id1'):
                    continue

                if in_particle_data:
                    if target_group != 'ALL' and target_group not in line_strip:
                        continue
                    try:
                        parts = line_strip.split()
                        if len(parts) >= 11:
                            p_id = parts[1]
                            p_group = parts[-1]
                            if target_group == 'ALL' or p_group == target_group:
                                target_ids.add(p_id)
                    except ValueError:
                        pass
                
                elif in_bond_data:
                    try:
                        parts = line_strip.split(maxsplit=2)
                        if len(parts) >= 2:
                            if parts[0] in target_ids or parts[1] in target_ids:
                                initial_bonds += 1  # type: ignore
                    except ValueError:
                        pass
                        
    except Exception as e:
        print(f"基准文件解析失败: {e}")
        sys.exit(1)
        
    if initial_bonds == 0:
        print("提示: 基准文件中有效粘结数为0，退出分析。")
        sys.exit(0)
        
    print(f"基准提取完成 | 目标颗粒: {len(target_ids)} 个 | 初始粘结数: {initial_bonds}")
    results.append((base_timestep, initial_bonds, initial_bonds, 0, 0.0))
    print("-" * 60)
    
    # 3. 遍历演化文件计算损伤
    for i, (timestep, filename) in enumerate(file_list, start=1):
        filepath = os.path.join(DATA_DIR, filename)
        current_bonds = 0
        in_bond_data = False
        
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line_strip = line.strip()
                    
                    if not line_strip:
                        in_bond_data = False
                        continue
                    if line_strip.startswith('bond data'):
                        in_bond_data = True
                        continue
                    
                    if in_bond_data:
                        if line_strip.startswith('id1'):
                            continue
                        
                        parts = line_strip.split(maxsplit=2)
                        if len(parts) >= 2:
                            if parts[0] in target_ids or parts[1] in target_ids:
                                current_bonds += 1  # type: ignore
                                
        except Exception as e:
            print(f"读取 {filename} 失败跳过: {e}")
            continue
            
        broken_bonds = initial_bonds - current_bonds  # type: ignore
        damage_ratio = broken_bonds / initial_bonds
        results.append((timestep, initial_bonds, current_bonds, broken_bonds, damage_ratio))
        
        # 终端进度输出
        print(f"文件: {filename:18s} | 时间步: {timestep:<8d} | "
              f"剩余粘结: {current_bonds:<6d} | 破坏数: {broken_bonds:<6d} | 破坏率: {damage_ratio:.4f}")

    # 4. 保存结果
    print("-" * 60)
    output_path = os.path.join(DATA_DIR, OUTPUT_FILE)
    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(['TimeStep', 'Initial_Bonds', 'Current_Bonds', 'Broken_Bonds', 'Damage_Ratio'])
            writer.writerows(results)
        print(f"数据已保存至: {output_path}")
    except Exception as e:
        print(f"保存文件失败: {e}")

if __name__ == "__main__":
    main()