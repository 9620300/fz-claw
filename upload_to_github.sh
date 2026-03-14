#!/bin/bash
# FZ-Claw GitHub 上传脚本

echo "========================================"
echo "FZ-Claw GitHub 上传脚本"
echo "========================================"

# 检查 git 是否安装
if ! command -v git &> /dev/null; then
    echo "错误: git 未安装"
    exit 1
fi

# 获取用户输入
echo ""
echo "请输入以下信息:"
echo ""

read -p "GitHub 用户名: " GITHUB_USER
read -p "仓库名称 (默认: fz-claw): " REPO_NAME
REPO_NAME=${REPO_NAME:-fz-claw}

# 初始化 git (如果尚未初始化)
if [ ! -d ".git" ]; then
    echo ""
    echo "初始化 git 仓库..."
    git init
    git add .
    git commit -m "Initial commit: FZ-Claw Exec Tool"
fi

# 创建 GitHub 仓库
echo ""
echo "创建 GitHub 仓库..."
echo ""

# 检查 gh CLI 是否可用
if command -v gh &> /dev/null; then
    gh repo create $REPO_NAME --public --source=. --description "Python implementation of exec tool inspired by OpenClaw, supports local/docker/pty/browser execution modes"
else
    echo "警告: gh CLI 未安装"
    echo "请手动创建仓库: https://github.com/new"
    echo ""
    echo "或者安装 gh CLI:"
    echo "  macOS: brew install gh"
    echo "  Linux: sudo apt install gh"
    echo ""
fi

# 询问用户是否要添加远程仓库
echo ""
read -p "是否添加远程仓库并推送? (y/n): " CONFIRM

if [ "$CONFIRM" = "y" ] || [ "$CONFIRM" = "Y" ]; then
    echo ""
    echo "添加远程仓库..."
    git remote add origin https://github.com/$GITHUB_USER/$REPO_NAME.git
    
    echo "推送代码..."
    git branch -M main
    git push -u origin main
    
    echo ""
    echo "========================================"
    echo "上传成功!"
    echo "仓库地址: https://github.com/$GITHUB_USER/$REPO_NAME"
    echo "========================================"
else
    echo ""
    echo "已跳过推送"
    echo ""
    echo "手动推送命令:"
    echo "  git remote add origin https://github.com/$GITHUB_USER/$REPO_NAME.git"
    echo "  git branch -M main"
    echo "  git push -u origin main"
fi
