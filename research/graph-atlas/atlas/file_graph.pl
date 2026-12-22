use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA;
use FileKind qw(kind);
my ($root,$show)=@ARGV;
die "expected mirror directory and optional issue" if !$root || @ARGV>2;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $g=index_by("whole/results/nineteenth/graphs.csv",qw(issue view));
my $links=index_by("results/nineteenth-linked.csv",qw(issue path));
my %parent=map {$_->{issue}=>$_} map {rows("results/nineteenth-".$_."census.csv")} ('','legacy-');
die "size" unless keys(%parent)==70 && keys(%$links)==54;
die "unknown issue" if defined $show && !$parent{$show};
my @fields=qw(java native jvm scripts other links unresolved submodules nested directories nodes edges);
print join(',',qw(issue repo parent entries),@fields,qw(cpg methods file_graph)),"\n" unless defined $show;
for my $k (sort keys %parent) {
    next if defined $show && $show ne $k;
    my $c=$parent{$k};
    my $p=$g->{"$k/all"};
    my $digest=Digest::SHA->new(256);
    my %n=map {$_=>0} @fields;
    my (%ids,%java,@alias);
    my $emit=sub {
        my $row=join("\t",@_)."\n";
        $digest->add($row);
        print $row if defined $show;
    };
    my @load=([$c->{repo},$c->{parent},'',0,$c->{entries}]);
    $emit->('node',0,'project',$c->{tree},'');
    $ids{''}=0;
    $n{nodes}++;
    while (my $task=shift @load) {
        my ($repo,$rev,$prefix,$dir,$expected)=@$task;
        open my $h,'-|','git','-C',"$root/$repo.git",'ls-tree','-rtz','--full-tree',$rev or die $!;
        local $/="\0";
        my $entries=0;
        while (<$h>) {
            chomp;
            my ($mode,$oid,$name)=/^(\d+) \w+ ([a-f0-9]{40})\t(.*)\z/s;
            die "entry $k" unless defined $name;
            my $path=$prefix.$name;
            my $up=$path;
            $up=~s{(^|/)[^/]+\z}{};
            die "directory $path" if !exists $ids{$up} || exists $ids{$path};
            my $id=$ids{$path}=$n{nodes}++;
            my $kind;
            if ($mode eq '040000') {
                $kind='directories';
            } else {
                $entries++;
                if ($mode=~/^100(?:644|755)$/) {
                    $kind=kind($path);
                    $java{$path}=$oid if $kind eq 'java';
                    $n{nested}++ if $dir;
                } else {
                    my $x=delete $links->{"$k/$path"};
                    die "link $path" unless $x && $x->{mode} eq $mode && $x->{object} eq $oid;
                    if ($mode eq '160000') {
                        $kind='submodules';
                        push @load,["nested/$x->{target}",$oid,"$path/",$id,$x->{entries}];
                    } elsif ($mode eq '120000') {
                        $kind='links';
                        if ($x->{entries}) {push @alias,[$id,$x->{target}]}
                        else {$n{unresolved}++}
                    } else {die "mode $mode"}
                }
            }
            $n{$kind}++;
            $emit->('node',$id,$kind,$oid,unpack('H*',$path));
            $emit->('contains',$ids{$up},$id);
            $n{edges}++;
        }
        close $h or die "$k tree";
        die "$k entries" unless $entries==$expected;
    }
    for my $a (@alias) {
        my ($id,$target)=@$a;
        die "$k alias" unless exists $ids{$target};
        $emit->('alias',$id,$ids{$target});
        $n{edges}++;
    }
    my $hash=Digest::SHA->new(256);
    $hash->add("$java{$_}  $_\n") for sort keys %java;
    die "graph $k" unless $hash->hexdigest eq $p->{manifest} && $p->{manifest} eq $c->{java_manifest_sha256}
        && $p->{parsed}==$n{java} && $p->{tree} eq $c->{tree} && $p->{parent} eq $c->{parent}
        && $p->{digest} eq $g->{"$k/prior"}{digest} && $n{links}==$c->{links} && $n{submodules}==$c->{submodules};
    my $cp=$n{nodes}++;
    $emit->('node',$cp,'cpg',$p->{digest},'');
    for my $path (sort keys %java) {
        $emit->('parsed',$cp,$ids{$path});
        $n{edges}++;
    }
    print join(',',@$c{qw(issue repo parent entries)},@n{@fields},@$p{qw(digest methods)},$digest->hexdigest),"\n" unless defined $show;
}
die "unused links" if !defined $show && keys %$links;
