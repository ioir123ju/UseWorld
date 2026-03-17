import os
import logging
from typing import Dict, List, Set
from typing import Optional, Any, Union
from datetime import datetime
import requests
import pandas as pd

logger = logging.getLogger("desktopenv.getter.file")


def get_content_from_vm_file(env, config: Dict[str, Any]) -> Any:
    """
    Config:
        path (str): absolute path on the VM to fetch
    """

    path = config["path"]
    file_path = get_vm_file(env, {"path": path, "dest": os.path.basename(path)})
    file_type, file_content = config['file_type'], config['file_content']
    if file_type == 'xlsx':
        if file_content == 'last_row':
            df = pd.read_excel(file_path)
            last_row = df.iloc[-1]
            last_row_as_list = last_row.astype(str).tolist()
            return last_row_as_list
    else:
        raise NotImplementedError(f"File type {file_type} not supported")


def get_cloud_file(env, config: Dict[str, Any]) -> Union[str, List[str]]:
    """
    Config:
        path (str|List[str]): the url to download from
        dest (str|List[str])): file name of the downloaded file
        multi (bool) : optional. if path and dest are lists providing
          information of multiple files. defaults to False
        gives (List[int]): optional. defaults to [0]. which files are directly
          returned to the metric. if len==1, str is returned; else, list is
          returned.
    """

    if not config.get("multi", False):
        paths: List[str] = [config["path"]]
        dests: List[str] = [config["dest"]]
    else:
        paths: List[str] = config["path"]
        dests: List[str] = config["dest"]
    cache_paths: List[str] = []

    gives: Set[int] = set(config.get("gives", [0]))

    for i, (p, d) in enumerate(zip(paths, dests)):
        _path = os.path.join(env.cache_dir, d)
        if i in gives:
            cache_paths.append(_path)

        if os.path.exists(_path):
            #return _path
            continue

        url = p
        response = requests.get(url, stream=True)
        response.raise_for_status()

        with open(_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

    return cache_paths[0] if len(cache_paths)==1 else cache_paths


def get_vm_file(env, config: Dict[str, Any]) -> Union[Optional[str], List[Optional[str]]]:
    """
    Config:
        path (str): absolute path on the VM to fetch
        dest (str): file name of the downloaded file
        multi (bool) : optional. if path and dest are lists providing
          information of multiple files. defaults to False
        gives (List[int]): optional. defaults to [0]. which files are directly
          returned to the metric. if len==1, str is returned; else, list is
          returned.
        only support for single file now:
        time_suffix(bool): optional. defaults to False. if True, append the current time in required format.
        time_format(str): optional. defaults to "%Y%m%d_%H%M%S". format of the time suffix.
    """
    time_format = "%Y%m%d_%H%M%S"
    if not config.get("multi", False):
        paths: List[str] = [config["path"]]
        dests: List[str] = [config["dest"]]
        if config.get("time_suffix", False):
            time_format = config.get("time_format", time_format)
            # Insert time before file extension.
            dests = [f"{os.path.splitext(d)[0]}_{datetime.now().strftime(time_format)}{os.path.splitext(d)[1]}" for d in dests]
    else:
        paths: List[str] = config["path"]
        dests: List[str] = config["dest"]


    cache_paths: List[str] = []

    gives: Set[int] = set(config.get("gives", [0]))

    for i, (p, d) in enumerate(zip(paths, dests)):
        _path = os.path.join(env.cache_dir, d)
        
        try:
            # Try to get file from VM
            file = env.controller.get_file(p)
            if file is None:
                logger.warning(f"Failed to get file from VM: {p}")
                if i in gives:
                    cache_paths.append(None)
                continue

            if i in gives:
                cache_paths.append(_path)
                
            # Write file with robust error handling
            try:
                # Ensure cache directory exists
                os.makedirs(env.cache_dir, exist_ok=True)
                
                with open(_path, "wb") as f:
                    f.write(file)
                logger.info(f"Successfully saved file: {_path} ({len(file)} bytes)")
                
            except IOError as e:
                logger.error(f"IO error writing file {_path}: {e}")
                if i in gives:
                    cache_paths[-1] = None  # Replace the path we just added with None
            except Exception as e:
                logger.error(f"Unexpected error writing file {_path}: {e}")
                if i in gives:
                    cache_paths[-1] = None
                    
        except Exception as e:
            logger.error(f"Error processing file {p}: {e}")
            if i in gives:
                cache_paths.append(None)
                
    return cache_paths[0] if len(cache_paths)==1 else cache_paths


def get_cache_file(env, config: Dict[str, str]) -> str:
    """
    Config:
        path (str): relative path in cache dir
    """

    _path = os.path.join(env.cache_dir, config["path"])
    assert os.path.exists(_path)
    return _path


def get_vm_directory(env, config: Dict[str, str]) -> str:
    """
    Download all files from a directory on the VM to local cache directory.
    This is used when the evaluation function needs to work with multiple files
    in a directory (e.g., reading all PDFs in a folder).
    
    Config:
        path (str): absolute path to directory on the VM
        dest (str): directory name in cache dir where files will be saved
    
    Returns:
        str: local path to the downloaded directory
    """
    vm_path = config["path"]
    dest_dir = config.get("dest", os.path.basename(vm_path.rstrip("/")))
    local_dir = os.path.join(env.cache_dir, dest_dir)
    
    # Ensure local directory exists
    os.makedirs(local_dir, exist_ok=True)
    
    # Get directory tree from VM
    try:
        directory_tree = env.controller.get_vm_directory_tree(vm_path)
        if directory_tree is None:
            logger.error(f"Failed to get directory tree from VM: {vm_path}")
            return local_dir
        if "error" in directory_tree:
            logger.error(f"Error in directory tree: {directory_tree['error']}")
            return local_dir
    except Exception as e:
        logger.error(f"Error getting directory tree from VM {vm_path}: {e}")
        return local_dir
    
    def _download_files_recursive(tree_node: Dict[str, Any], vm_base_path: str, local_base_path: str):
        """Recursively download files from directory tree."""
        node_type = tree_node.get("type")
        node_name = tree_node.get("name", "")
        
        if node_type == "file":
            # Download single file
            vm_file_path = os.path.join(vm_base_path, node_name).replace("\\", "/")
            local_file_path = os.path.join(local_base_path, node_name)
            
            try:
                file_content = env.controller.get_file(vm_file_path)
                if file_content is not None:
                    os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
                    with open(local_file_path, "wb") as f:
                        f.write(file_content)
                    logger.debug(f"Downloaded file: {vm_file_path} -> {local_file_path}")
                else:
                    logger.warning(f"Failed to download file: {vm_file_path}")
            except Exception as e:
                logger.warning(f"Error downloading file {vm_file_path}: {e}")
        elif node_type == "directory":
            # Process directory
            vm_dir_path = os.path.join(vm_base_path, node_name).replace("\\", "/")
            local_dir_path = os.path.join(local_base_path, node_name)
            os.makedirs(local_dir_path, exist_ok=True)
            
            # Process children
            children = tree_node.get("children", [])
            for child in children:
                _download_files_recursive(child, vm_dir_path, local_dir_path)
    
    # Download all files recursively
    # The root node is a directory node, so we start from its children
    # But we need to handle the case where vm_path itself is the base
    try:
        # The directory_tree root node represents the directory itself
        # We process its children, using vm_path as the base VM path
        children = directory_tree.get("children", [])
        for child in children:
            _download_files_recursive(child, vm_path, local_dir)
        logger.info(f"Downloaded directory {vm_path} to {local_dir}")
    except Exception as e:
        logger.error(f"Error downloading directory {vm_path}: {e}")
    
    return local_dir
