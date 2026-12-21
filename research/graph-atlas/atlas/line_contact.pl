use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
use Cwd qw(abs_path);

my $cache=abs_path(shift // die "supply the intake 17 mirror directory");
die "arguments" if @ARGV;
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $dir='whole/results/line-transfer';
my $w=index_by("$dir/witnesses.csv",qw(issue id));
my $roles=index_by('results/seventeenth-roles.csv',qw(issue id));
my $edits=index_by('results/seventeenth-lines.csv',qw(issue id));
my $cases=index_by('results/seventeenth-pairs.csv','issue');
my $graphs=index_by('whole/results/seventeenth/graphs.csv',qw(issue view));
my $used=index_by("$dir/graphs.csv",'issue');
for my $q (keys %$used) {
    my $g=$graphs->{"$q/all"};
    my $r=$used->{$q};
    die "$q graph" unless $g && $g->{digest} eq $r->{graph} && $g->{parent} eq $cases->{$q}{parent};
    for my $f (qw(methods nodes edges)) { die "$q $f" unless $r->{$f}==$g->{$f} }
}
my (%paths,%seen,%node);
for my $h (rows("$dir/hops.csv")) {
    my ($q,$id,$n)=@$h{qw(issue id node)};
    my $k="$q/$id";
    my $p=$paths{$k} //= [];
    die "$k step" unless $w->{$k} && !$seen{"$k/$n"}++ && $h->{step}==@$p && $n>0 && $n<=$used->{$q}{nodes};
    my $key=join '/',@$h{qw(owner line op decl)};
    die "$k node" unless ($node{"$q/$n"} //= $key) eq $key;
    if (@$p) {
        my $a=$p->[-1];
        die "$k link" unless $h->{to}==$a->{node} && $h->{edge} ne 'seed';
        if ($h->{edge}=~/^(load|use)$/) {
            die "$k read" unless $a->{op} eq 'read' && $a->{decl}==$n
                && ($h->{edge} eq 'load' ? $h->{op}=~/^(instance|static)$/ : $h->{op}=~/^(local|parameter)$/);
        } elsif ($h->{edge} eq 'store') {
            die "$k store" unless $h->{op} eq 'write' && $h->{decl}==$a->{node} && $a->{op}=~/^(instance|static)$/;
        }
    } else {
        die "$k start" unless $h->{edge} eq 'seed' && !$h->{to} && ($h->{exact} || $h->{log});
    }
    push @$p,$h;
}

sub changed {
    my ($q,$file,$lo,$hi)=@_;
    my ($repo,$parent,$fix)=@{$cases->{$q}}{qw(repo parent fix)};
    open my $h,'-|','git','-C',"$cache/$repo.git",'diff','--no-ext-diff','--no-textconv',
        '--no-renames','--diff-algorithm=myers','--unified=0',$parent,$fix,'--',$file or die $!;
    my (@removed,@inserted);
    my $hunks=0;
    while (<$h>) {
        next unless /^@@ /;
        ++$hunks;
        my ($start,$count)=/^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@/ or die "$q hunk";
        if (($count // 1)==0) {
            push @inserted,$start if $start>=$lo && $start<$hi;
        } else {
            push @removed,grep {$_>=$lo && $_<=$hi} $start..($start+($count // 1)-1);
        }
    }
    close $h or die "$q $file";
    die "$q file" unless $hunks;
    return (\@removed,\@inserted);
}

die "label count" unless keys(%$roles)==keys(%$edits) && keys(%$roles)==24;
die "missing witness" if grep {!$w->{$_} || !$w->{$_}{edited} || !$roles->{$_}} keys %$edits;
my @types=qw(local parameter instance static);
print join(',',qw(issue id role production raw_exact raw_methods deep_receiver isolated root first_line last_op last_line),
    @types,qw(argument return control removed inserted gap_old gap_boundary end_old end_boundary)),"\n";
for my $k (sort keys %$w) {
    my $r=$w->{$k};
    my ($q,$id,$d,$m,$b)=@$r{qw(issue id raw_exact raw_methods deep_receiver)};
    my $p=$paths{$k} // [];
    die "$k path" unless @$p==$d+1 && (!@$p || $p->[-1]{owner}==$id);
    die "$k isolation" unless $r->{isolated}==($d==2 && $m<0 && $b<0 && $r->{production} ? 1:0);
    my ($role,@diff)=('other',('')x6);
    if ($r->{edited}) {
        my $e=$edits->{$k};
        $role=$roles->{$k}{role};
        die "$k edit" unless $e && $e->{raw_exact}==$d && $e->{raw_methods}==$m && $e->{deep_receiver}==$b;
        my ($file,$lo,$hi)=$e->{method}=~/^(.+\.java):(\d+)-(\d+) / or die "$k span";
        my ($old,$add)=changed($q,$file,$lo,$hi);
        my (@old,@add);
        for my $h (@$p) {
            next unless $h->{owner}==$id;
            my $line=$h->{line};
            die "$k span $line" unless $line>=$lo && $line<=$hi;
            push @old,map {abs($line-$_)} @$old;
            push @add,map {min(abs($line-$_),abs($line-$_-1))} @$add;
        }
        my $end=@$p ? $p->[-1]{line}:undef;
        @diff=(scalar @$old,scalar @$add,@old ? min(@old):'',@add ? min(@add):'',
            @old ? min(map {abs($end-$_)} @$old):'',
            @add ? min(map {min(abs($end-$_),abs($end-$_-1))} @$add):'');
    } else {
        die "$k other" unless $d==2 && !$roles->{$k};
    }
    my (%count,@trace);
    for my $h (@$p) {
        ++$count{$h->{op}};
        ++$count{$h->{edge}};
    }
    @trace=@$p ? ($p->[0]{log}?'log':'line',$p->[0]{line},$p->[-1]->{op},$p->[-1]->{line}) : ('')x4;
    print join(',', $q,$id,$role,$r->{production},$d,$m,$b,$r->{isolated},@trace,
        (map {$count{$_}//0} @types,qw(argument return control)),@diff),"\n";
}
