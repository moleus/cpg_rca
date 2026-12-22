use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use ApacheFields qw(production digest log_lines);
use Digest::SHA qw(sha256_hex);
use ReportFields qw(fields);

my $root=shift or die 'expected mirror root';
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my %need=map {$_->{issue}=>$_} rows('results/path-rescue-cases.csv');

sub git_data {
    my ($cache,@args)=@_;
    open my $h,'-|','git','-C',$cache,@args or die $!;
    local $/;
    my $data=<$h>;
    close $h or die "@args";
    return $data;
}

sub hunks {
    my ($cache,$wave,$p)=@_;
    my ($k,$a,$b)=@$p{qw(issue parent fix)};
    die $k if grep {!/^[a-f0-9]{40}$/} ($a,$b);
    my @paths=grep {production($_,$wave)} split /\0/,git_data($cache,'diff-tree','--no-renames',
        '--diff-filter=M','-r','--name-only','-z',$a,$b);
    die "$k paths" unless @paths==$p->{files} && @paths;
    my $diff=git_data($cache,'diff','--no-ext-diff','--no-textconv','--no-renames',
        '--diff-filter=M','--full-index','--unified=0',$a,$b,'--',@paths);
    my ($file,%h);
    for(split /\n/,$diff) {
        if (m{^diff --git a/(.+) b/\1$}) {$file=$1}
        if (/^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@/) {
            push @{$h{$file}},[$1,$2//1];
        }
    }
    die "$k hunks" if keys(%h)!=@paths || grep {!exists $h{$_}} @paths;
    return (\%h,sha256_hex($diff));
}

sub owners {
    my ($k,$targets,$h)=@_;
    my @spans;
    for my $t(@$targets) {
        my ($path,$lo,$hi,$name)=$t=~/^(.+\.java):(\d+)-(\d+) (.+)$/ or die $t;
        die $t unless $h->{$path} && $lo>0 && $hi>=$lo;
        push @spans,[$path,$lo,$hi,$name];
    }
    my (%touched,%direct,%old);
    for my $file(keys %$h) {
        for my $edit(@{$h->{$file}}) {
            my ($at,$n)=@$edit;
            for my $pos($at..$at+($n ? $n-1 : 0)) {
                my @here=grep {$_->[0] eq $file && $_->[1]<=$pos && $pos<=$_->[2]-(!$n)} @spans;
                for my $s(@here) {
                    $touched{$s}=1;
                    next if grep {$_->[1]>=$s->[1] && $_->[2]<=$s->[2] && ($_->[1]>$s->[1] || $_->[2]<$s->[2])} @here;
                    $direct{$s}=1;
                    $old{$s}=1 if $n;
                }
            }
        }
    }
    die "$k spans" unless keys(%touched)==@spans;
    return (scalar keys %direct,scalar keys %old,grep {$direct{$_}} @spans);
}

my @cols=qw(log_file log_method frame_file frame_method frame_span);
my %out;
for my $w(qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth)) {
    my %targets;
    for my $t(rows("whole/results/$w/targets.tsv.gz")) {
        push @{$targets{$t->{issue}}},$t->{method};
    }
    for my $p(rows("results/$w-pairs.csv")) {
        my ($k,$repo)=@$p{qw(issue repo)};
        my $r=delete $need{$k} or next;
        die "$k labels" unless $repo eq $r->{repo} && @{$targets{$k}}==$r->{gold};
        my $f=fields("$root/$w",$k);
        die "$k digest" unless digest($f) eq $p->{fields_sha256};
        my @logs=log_lines($f->{description});
        die "$k logs" unless @logs==$p->{logs};
        my @frames;
        while ($f->{description}=~/\bat [\w.\$]+\.(\w[\w\$]*|<init>)\(([\w\$]+)\.java:(\d+)\)/gu) {
            push @frames,[$1,$2,$3];
        }
        my ($h,$digest)=hunks("$root/$w/$repo.git",$w,$p);
        my ($direct,$old,@here)=owners($k,$targets{$k},$h);
        my %flags;
        for my $s(@here) {
            my ($file,$lo,$hi,$name)=@$s;
            my ($stem)=$file=~m{([^/]+)\.java$} or die $file;
            $flags{log_file}=1 if grep {/(?<![\w\$])\Q$stem\E(?![\w\$])/u} @logs;
            $flags{log_method}=1 if grep {/(?<![\w\$])\Q$name\E(?![\w\$])/u} @logs;
            for my $frame(@frames) {
                my ($method,$base,$line)=@$frame;
                next unless $base eq $stem;
                $flags{frame_file}=1;
                $flags{frame_method}=1 if $name eq $method || ($method eq '<init>' && $name eq $stem);
                $flags{frame_span}=1 if $lo<=$line && $line<=$hi;
            }
        }
        $out{$k}=join(',',$k,$w,$repo,$r->{gold},$direct,$old,scalar @logs,scalar @frames,
            (map {$flags{$_}//0} @cols),$digest);
    }
}
die join(' ',keys %need) if %need;
print join(',',qw(issue wave repo labels direct changed_existing logs frames),@cols,'patch_sha256'),"\n";
print "$out{$_}\n" for sort keys %out;
