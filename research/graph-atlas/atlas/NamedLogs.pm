package NamedLogs;
use strict;
use warnings;
use ApacheFields qw(production);
use Encode qw(encode_utf8);
use Exporter 'import';
our @EXPORT_OK=qw(named_files count_names recover categories source_sites);
sub categories {
    my %names;
    for my $l (@_) {
        next unless $l=~/\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b[\t :\]-]+(?:\[[^\]\r\n]{1,120}\]\s*){0,3}([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)(?:\$[\w\$]+)?(?=[\s:\[,(\]-]|$)/;
        my ($lv,$cls)=($1,$2);
        $names{$cls}{$lv eq 'WARNING'?'WARN':$lv}=1;
    }
    return \%names;
}
sub source_sites {
    my ($text,$stem,$classes)=@_;
    my $code=$text;
    $code=~s{("""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|//[^\n]*|/\*[\s\S]*?\*/)}{my $token=$1; $token=~s/[^\n]/ /g; $token}ge;
    my ($pkg)=$code=~/^\s*package\s+([\w\$.]+)\s*;/m;
    return () unless defined $pkg;
    my $name="$pkg.$stem";
    return () unless exists $classes->{$name};
    my %bindings;
    while ($code=~/\b([\w\$]+)\s*=\s*(?:[\w\$.]+\.)?(?:getLogger|getLog)\s*\(\s*\Q$stem\E\s*\.class(?:\.getName\(\))?\s*\)/g) {
        $bindings{$1}=1;
    }
    my @out;
    my $i=0;
    for my $line (split /\n/,$code) {
        ++$i;
        while ($line=~/\b([\w\$]+)\s*\.\s*(trace|debug|info|warn|error|fatal)\s*\(/g) {
            my ($owner,$lv,$col)=($1,uc($2),$-[0]+1);
            next unless $classes->{$name}{$lv};
            next unless $bindings{$owner} || $owner=~/^(?:log|logger)$/i;
            push @out,[$name,$lv,$i,$col,$bindings{$owner}?1:0];
        }
    }
    return @out;
}
sub recover {
    my ($root,$meta,$lines)=@_;
    my ($repo,$wave,$parent)=@$meta;
    my $dir="$root/$wave/$repo.git";
    my $classes=categories(@$lines);
    my %stems=map { (split /\./)[-1]=>1 } keys %$classes;
    return [] unless %stems;
    my (%counts,@out);
    for my $path (split /\0/,git($dir,'ls-tree','-r','--name-only','-z',$parent)) {
        next unless $path=~m{(?:^|/)([^/]+)\.java$} && $stems{$1};
        my $stem=$1;
        die "path" if $path=~/[\r\n\t]/;
        my $src=git($dir,'cat-file','blob',"$parent:$path");
        for my $r (source_sites($src,$stem,$classes)) {
            my ($name,$lv,$n,$col,$binding)=@$r;
            ++$counts{$name}{$lv};
            push @out,[$path,$n,$col,$lv,$binding,$name];
        }
    }
    for my $r (@out) {
        my $name=pop @$r;
        push @$r,$counts{$name}{$r->[3]};
    }
    return \@out;
}
sub count_names {
    my ($base,$qualified,$logs)=@_;
    my @out=(0,0,0);
    for my $l (@$logs) {
        next unless $l=~/(?<![\w\$])\Q$base\E(?!\w)/;
        ++$out[0];
        next unless defined $qualified && $l=~/(?<![\w\$.])\Q$qualified\E(?!\w)/;
        ++$out[1];
        ++$out[2] if $l=~/\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b[\t :\]-]+(?:\[[^\]\r\n]{1,120}\]\s*){0,3}\Q$qualified\E(?:\$[\w\$]+)?(?=[\s:\[,(\]-]|$)/;
    }
    return @out;
}
sub git {
    my ($path,@args)=@_;
    open my $h,'-|','git','--no-replace-objects','-C',$path,@args or die $!;
    local $/;
    my $b=<$h>;
    close $h or die "$path @args";
    return $b;
}
sub named_files {
    my ($root,$meta,$pair,$logs)=@_;
    my ($repo,$wave,$parent)=@$meta;
    my (undef,undef,$fix,$count)=@$pair;
    my $dir="$root/$wave/$repo.git";
    my @paths=grep { production($_) } split /\0/,git($dir,'diff-tree','--no-commit-id','--no-renames','--diff-filter=M','-r','-z','--name-only',$parent,$fix);
    die "$fix file count" unless $count==@paths;
    my @files=(0,0,0);
    my @lines=map { encode_utf8($_) } @$logs;
    my $nopackage=0;
    for my $name (@paths) {
        my ($base)=$name=~m{(?:^|/)([^/]+)\.java$};
        next unless grep { /(?<![\w\$])\Q$base\E(?!\w)/ } @lines;
        my $src=git($dir,'cat-file','blob',"$parent:$name");
        my ($package)=$src=~/^\s*package\s+([\w\$.]+)\s*;/m;
        ++$nopackage unless defined $package;
        my @n=count_names($base,defined($package)?"$package.$base":undef,\@lines);
        for my $j (0..2) {++$files[$j] if $n[$j]}
    }
    return ($count,@files,$nopackage);
}
1;
