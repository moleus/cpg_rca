use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use Digest::SHA qw(sha256_hex);
my $root=shift or die "root";
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my (%panel,%bywave);
for my $s (rows('results/patch-scope.csv'),grep {$_->{wave}=~/^(seventeenth|eighteenth)$/} rows('results/remote-panel.csv')) {
    die "duplicate $s->{issue}" if $panel{$s->{issue}};
    $panel{$s->{issue}}=$s;
    $bywave{$s->{wave}}++;
}
die "panel" unless keys(%panel)==312;
my ($seen,$total,%files);
for my $wave (sort keys %bywave) {
    my %pairs=map {$_->{issue}=>$_} rows("results/$wave-pairs.csv");
    if ($wave eq 'nineteenth') {
        $pairs{$_->{issue}}=$_ for rows('results/nineteenth-legacy-pairs.csv');
    }
    for my $r (rows("whole/results/$wave/targets.tsv.gz")) {
        my ($q,$m)=@$r{qw(issue method)};
        my $s=$panel{$q};
        next unless $s && $wave eq $s->{wave};
        my $p=$pairs{$q};
        die "wrong repo $q" unless $p->{repo} eq $s->{repo};
        $m=~/^([^,\t]+):(\d+)-(\d+) ([^,]+)$/ or die $m;
        my ($path,$start,$end,$method)=($1,$2,$3,$4);
        die $m if $start>$end;
        my $group=$files{"$wave/$q/$path"} //= {pair=>$p,path=>$path,wave=>$wave};
        die $m if $group->{labels}{$m}++;
        push @{$group->{spans}},[$start,$end,$method];
        $s->{count}++;
        $total++;
    }
}
for my $s (values %panel) {
    die "gold $s->{issue}" unless ($s->{count}//0)==$s->{gold};
}
die "targets" unless $total==1200;
print join(',',qw(wave issue path start end method nested old_lines gaps inside_lines inside_gaps outside_lines outside_gaps classification before after hunks)),"\n";
for my $key (sort keys %files) {
    my $g=$files{$key};
    my ($p,$file,$wave)=@$g{qw(pair path wave)};
    my ($q,$repo,$parent,$fix)=@$p{qw(issue repo parent fix)};
    my @git=('git','-C',"$root/$wave/$repo.git");
    my @spans=@{$g->{spans}};
    for my $outer (sort {$a->[0]<=>$b->[0]} @spans) {
        my ($start,$end,$name)=@$outer;
        my @nested=sort {$a->[0]<=>$b->[0]} grep {
            $_->[0]>=$start && $_->[1]<=$end && ($_->[0]>$start || $_->[1]<$end)
        } @spans;
        next unless @nested;
        my ($before,$after)=map {
            open my $h,'-|',@git,'rev-parse','--verify',"$_:$file" or die $!;
            chomp(my $oid=<$h>);
            close $h or die $file;
            die $file unless $oid=~/^[0-9a-f]{40}$/;
            $oid
        } ($parent,$fix);
        open my $d,'-|',@git,'diff','--diff-algorithm=myers','--no-indent-heuristic','--no-ext-diff',
            '--no-textconv','--no-color','--unified=0',$before,$after or die $!;
        my (@old,@gaps,@hunks);
        while (<$d>) {
            next unless /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/;
            my ($line,$n,$new,$len)=($1,$2//1,$3,$4//1);
            push @hunks,join(' ',$line,$n,$new,$len);
            if ($n) {
                push @old,grep {$_>=$start && $_<=$end} $line..$line+$n-1;
            } elsif ($line>=$start && $line<$end) {
                push @gaps,$line;
            }
        }
        close $d or die "$q diff";
        die "$q binary" unless @hunks;
        my @outside;
        for my $mode (0,1) {
            my @own;
            for my $point ($mode?@gaps:@old) {
                push @own,$point unless grep {$_->[0]<=$point && $point+$mode<=$_->[1]} @nested;
            }
            push @outside,\@own;
        }
        my ($a1,$a2)=map {scalar @$_} @outside;
        my ($n1,$n2)=(@old+0,@gaps+0);
        my $role=$a1+$a2 ? 'own' : $n1+$n2 ? 'enclosing_only' : 'no_contact';
        print join(',',$wave,$q,$file,$start,$end,$name,
            join(' ',map {"$_->[0]-$_->[1]/$_->[2]"} @nested),
            $n1,$n2,$n1-$a1,$n2-$a2,(map {join(' ',@$_)} @outside),
            $role,$before,$after,sha256_hex(join("\n",@hunks)."\n")),"\n";
        $seen++;
    }
}
die "missing spans" unless $seen;
