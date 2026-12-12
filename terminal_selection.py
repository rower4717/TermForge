"""Selection geometry: exclude terminal padding while preserving indentation."""
def spans(lengths, first, last):
    first,last=sorted((first,last))
    result=[]
    for row in range(max(1,first[0]),min(len(lengths),last[0])+1):
        length=lengths[row-1]
        start=min(length,first[1]) if row==first[0] else 0
        end=min(length,last[1]) if row==last[0] else length
        if start<end:result.append((row,start,end))
    return result

def copy_selection(ranges, read):
    if not ranges:return None
    lines=[]
    previous=ranges[0][0]
    for row,start,end in ranges:
        lines.extend([""]*(row-previous))
        if row!=previous:lines[-1]=read(row,start,end)
        else:lines.append(read(row,start,end))
        previous=row
    return "\n".join(lines)
