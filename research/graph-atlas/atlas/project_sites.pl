use strict;
use warnings;
use JSON::PP qw(decode_json);
use IPC::Open2;
my ($root,$extra)=@ARGV;
die "expected cache" unless defined $root;
die "expected --ninth" if defined $extra && $extra ne '--ninth';
my (%cases,%sites,%roots,%gold,%counts,@order);
for my $tag (qw(project ninth)) {
    open my $f,'<',"results/$tag-census.csv" or die $!;
    <$f>;
    while (<$f>) {
        my ($k,$repo,$wave)=split /,/;
        die $k if exists $cases{$k};
        $cases{$k}=[$repo,$wave];
        push @order,$k;
    }
    close $f or die $!;
}
sub lines {
    my ($file,$fn)=@_;
    open my $z,'-|','gzip','-dc',$file or die $!;
    die $file unless <$z>=~/^issue\t/;
    while (<$z>) {chomp; $fn->(split /\t/)}
    close $z or die $!;
}
sub span {
    my ($table,$k,$label)=@_;
    die "unknown $k" unless exists $cases{$k};
    die $label unless $label=~/^(.+\.java):(\d+)-(\d+) /;
    push @{$table->{$k}{$1}},[$2,$3];
}
lines('results/project-roots.tsv.gz',sub {
    my ($k,$kind,undef,$label)=@_;
    span(\%roots,$k,$label) if $kind eq 'log';
});
lines('results/project-sites.tsv.gz',sub {
    my ($k,$p,$line,$column,$level,$typed,$n)=@_;
    die "bad site $k" unless exists $cases{$k} && $line>0 && $column>0 && $n>0 && $typed=~/^[01]$/;
    die "duplicate site" if $counts{$k}{$p}{$line}{$column}++;
    push @{$sites{$k}},[$p,$line,$typed,$n];
});
if ($extra) {
    lines('whole/results/ninth/targets.tsv.gz',sub {
        my ($k,$label)=@_;
        die $k unless $cases{$k}[1] eq 'ninth';
        span(\%gold,$k,$label);
    });
}
sub inside {
    my ($table,$k,$p,$n)=@_;
    return scalar grep {$_->[0]<=$n && $_->[1]>=$n} @{$table->{$k}{$p}//[]};
}
print "issue,repo,dataset,sites,bound,unique,bound_unique,prior_overlap,extra,extra_bound_unique,target_file,target_method,unique_target_method\n";
for my $k (@order) {
    my ($repo,$wave)=@{$cases{$k}};
    my @hits=@{$sites{$k}//[]};
    my $old=$wave ne 'ninth';
    if ($old && @hits) {
        open my $gzip,'-|','gzip','-dc',"$root/remote/$repo/$k.gz" or die $!;
        my $pid=open2(my $from,'<&'.fileno($gzip),'jq','-ce','[.issue,.repo,.gold]');
        my $row=<$from> // die $k;
        die "extra input" if <$from>;
        close $from or die $!;
        waitpid $pid,0;
        die "jq $k" if $?;
        close $gzip or die $k;
        my ($issue,$project,$labels)=@{decode_json($row)};
        die $k unless $issue eq $k && $repo eq $project && @$labels;
        span(\%gold,$k,$_) for @$labels;
    }
    my ($b,$u,$bu,$prior,$extra_one,$file,$matched,$strict)=(0)x8;
    for my $h (@hits) {
        my ($path,$line,$bound,$n)=@$h;
        $b+=$bound;
        $u+=$n==1;
        $bu+=$bound && $n==1;
        my $common=inside(\%roots,$k,$path,$line);
        $prior+=!!$common;
        $extra_one+=!$common && $bound && $n==1;
        $file+=!!($gold{$k}{$path} && @{$gold{$k}{$path}});
        my $target=inside(\%gold,$k,$path,$line);
        $matched+=!!$target;
        $strict+=$target && $bound && $n==1;
    }
    my @comp=$old?($prior,@hits-$prior,$extra_one):('')x3;
    my @label=$old || $extra?($file,$matched,$strict):('')x3;
    print join(',',$k,$repo,$wave,scalar(@hits),$b,$u,$bu,@comp,@label),"\n";
}
