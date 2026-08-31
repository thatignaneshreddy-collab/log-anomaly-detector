from format_adapters.registry import get_adapter

line = '081109 203615 148 INFO dfs.DataNode$PacketResponder: PacketResponder 1 for block blk_38865049064139660 terminating'

adapter = get_adapter('hdfs')
result = adapter.parse_line(line)
block_id = adapter.extract_group_id(line)

print("Parsed result:", result)
print("Block ID:", block_id)